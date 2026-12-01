"""Configuration, private run state, and storage admission checks."""

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile


EFI_SIZE_GIB = 1
MIN_ROOT_BYTES = 5_000_000_000  # Ubuntu Server's minimum ISO installation storage


class SetupError(Exception):
    """An actionable failure that must stop the current phase."""


def require(condition, message):
    if not condition:
        raise SetupError(message)


def load_config(path):
    data = json.loads(Path(path).read_text())
    require(data.get("schema") == 1, "Expected configuration schema 1")
    for key in ("pxe_interface", "uplink_interface"):
        require(re.fullmatch(r"[a-zA-Z0-9_.:-]{1,15}", data.get(key, "")), f"Invalid {key}")
    require(data["pxe_interface"] != data["uplink_interface"], "PXE and uplink interfaces must differ")
    network = ipaddress.ip_network(data["subnet"], strict=True)
    require(network.version == 4 and network.is_private, "Use a private IPv4 provisioning subnet")
    require(network.prefixlen >= 24, "Provisioning subnet must be /24 or smaller")
    for key in ("server_ip", "target_ip"):
        address = ipaddress.ip_address(data[key])
        require(address in network and address not in (network.network_address, network.broadcast_address), f"Invalid {key}")
    require(data["server_ip"] != data["target_ip"], "Server and target addresses must differ")
    mac = data.get("target_mac", "").lower()
    require(re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac), "Measure and configure target_mac")
    require(not int(mac[:2], 16) & 1 and mac != "00:00:00:00:00:00", "Target MAC must be unicast")
    data["target_mac"] = mac
    require(re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", data["username"]), "Invalid username")
    require(data["username"] not in ("root", "nobody"), "Choose an ordinary operator account")
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]", data["hostname"]), "Invalid hostname")
    require(type(data["http_port"]) is int and 1024 <= data["http_port"] <= 65535, "Invalid HTTP port")
    # Keep the legacy field in the digest so existing private runs can resume.
    if "root_gib" in data:
        require(type(data["root_gib"]) is int and 16 <= data["root_gib"] <= 512, "Invalid legacy root partition size")
    require(re.fullmatch(r"ubuntu-24\.04\.\d+-live-server-amd64\.iso", data["iso_filename"]), "Use an Ubuntu 24.04 amd64 server ISO filename")
    require(data["release_url"] == "https://releases.ubuntu.com/24.04/", "Use the official Ubuntu release directory")
    require(data["timezone"] == "Etc/UTC", "Use Etc/UTC; change timezone after installation if desired")
    for address in data["dns_servers"]:
        require(ipaddress.ip_address(address).version == 4, "DNS servers must be IPv4 addresses")
    require(bool(data["dns_servers"]), "Configure at least one reachable DNS server")
    return data


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def write_private(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    fd, temporary = tempfile.mkstemp(prefix=".shuttle-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class Run:
    def __init__(self, directory, config):
        self.root = Path(directory).resolve()
        self.config = config
        self.path = self.root / "run.json"
        require(self.path.is_file(), "Initialize this run first: ./shuttle init")
        self.data = json.loads(self.path.read_text())
        require(self.data["config_digest"] == digest(config), "Configuration changed; restore it or create a separate run directory")
        require(self.root.stat().st_mode & 0o077 == 0, "Run directory must have mode 700")

    def save(self):
        write_private(self.path, json.dumps(self.data, indent=2) + "\n")

    def secret(self, name):
        path = self.root / "private" / name
        require(path.stat().st_mode & 0o077 == 0, f"Private file permissions are too broad: {name}")
        return path.read_text().strip()


def initialize(directory, config):
    root = Path(directory).resolve()
    require(not root.exists() or not any(root.iterdir()), "Run directory is not empty; resume it instead of overwriting credentials")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    root.chmod(0o700)
    for name in ("private", "http", "http/scripts", "tftp", "reports", "assets"):
        (root / name).mkdir(mode=0o700, parents=True, exist_ok=True)
    password = secrets.token_urlsafe(18)
    write_private(root / "private/password", password + "\n")
    result = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password + "\n", text=True, capture_output=True, check=True)
    write_private(root / "private/password.hash", result.stdout)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "shuttle-live-installer", "-f", str(root / "private/installer_key")], check=True)
    write_private(root / "run.json", json.dumps({"schema": 1, "run_id": secrets.token_hex(8), "config_digest": digest(config), "phase": "initialized"}, indent=2) + "\n")
    return Run(root, config)


def select_disk(report, serial, allow_existing=False):
    """Never choose by device index, size alone, model, or first-match order."""
    require(report.get("uefi") is True, "Installation requires a confirmed UEFI boot")
    require(serial and serial.strip() == serial and not serial.startswith("REPLACE"), "Provide the measured, stripped short serial")
    matches = [disk for disk in report["disks"] if disk["serial"].strip() == serial]
    require(len(matches) == 1, "Short serial must identify exactly one whole disk")
    disk = matches[0]
    require(re.fullmatch(r"[A-Za-z0-9_.:-]+", disk.get("udev_serial", "")), "Missing or unsafe udev ID_SERIAL; do not guess its NVMe suffix")
    require(int(disk["size_bytes"]) >= EFI_SIZE_GIB * 1024**3 + MIN_ROOT_BYTES, "Disk cannot fit the EFI partition and minimum Ubuntu root filesystem")
    require(not disk.get("mounted"), "Selected disk has mounted filesystems")
    require(
        allow_existing or not (disk.get("has_children") or disk.get("signatures")),
        "Disk contains data/signatures; obtain target-specific erase approval before using --allow-existing-data",
    )
    return disk

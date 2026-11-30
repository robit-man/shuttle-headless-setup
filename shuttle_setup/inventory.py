"""Read-only target inventory; also executable inside the live installer."""

import json
from pathlib import Path
import subprocess


def output(args):
    return subprocess.check_output(args, text=True).strip()


def walk(block):
    yield block
    for child in block.get("children", []):
        yield from walk(child)


def collect():
    blocks = json.loads(output(["lsblk", "--bytes", "--tree", "--json", "-o", "PATH,TYPE,SIZE,MODEL,SERIAL,FSTYPE,MOUNTPOINTS"]))["blockdevices"]
    disks = []
    for block in blocks:
        if block["type"] != "disk":
            continue
        props = dict(line.split("=", 1) for line in output(["udevadm", "info", "--query=property", "--name", block["path"]]).splitlines() if "=" in line)
        signatures = json.loads(output(["wipefs", "--json", "--no-act", block["path"]]))["signatures"]
        disks.append(
            {
                "path": block["path"],
                "serial": (block.get("serial") or "").strip(),
                "udev_serial": props.get("ID_SERIAL", ""),
                "size_bytes": int(block["size"]),
                "model": (block.get("model") or "").strip(),
                "has_children": bool(block.get("children")),
                "mounted": any(any(item.get("mountpoints") or []) for item in walk(block)),
                "signatures": signatures,
            }
        )
    keys = []
    public = Path("/etc/ssh/ssh_host_ed25519_key.pub")
    if public.exists():
        keys = output(["ssh-keygen", "-lf", str(public)]).split()[1:2]
    return {
        "uefi": Path("/sys/firmware/efi").is_dir(),
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "macs": sorted(p.read_text().strip().lower() for p in Path("/sys/class/net").glob("*/address")),
        "disks": disks,
        "host_fingerprints": keys,
    }


if __name__ == "__main__":
    print(json.dumps(collect()))

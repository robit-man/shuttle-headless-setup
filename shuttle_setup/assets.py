"""Authenticated Ubuntu assets; no installer images are shipped in the repo."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request

from .core import require, write_private


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def expected_hash(manifest, name):
    matches = re.findall(r"^([0-9a-f]{64}) [ *]" + re.escape(name) + r"$", manifest, re.MULTILINE)
    require(len(matches) == 1, "ISO must appear exactly once in the authenticated SHA256SUMS")
    return matches[0]


def download(url, path, limit):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    partial = path.with_name(path.name + ".download")
    require(not partial.exists(), f"Retained download exists; inspect it before removing: {partial.name}")
    total = 0
    try:
        with urllib.request.urlopen(url, timeout=60) as source, partial.open("xb") as target:
            while chunk := source.read(1024 * 1024):
                total += len(chunk)
                require(total <= limit, "Download exceeds its declared byte limit")
                target.write(chunk)
        partial.replace(path)
    except BaseException:
        # Keep the exact partial file for diagnosis. It is never a boot asset.
        raise


def prepare(run, cache=None):
    c, root = run.config, run.root
    require(not (root / "network-started").exists(), "Stop this run's boot services before preparing or replacing assets")
    for name in ("SHA256SUMS", "SHA256SUMS.gpg"):
        download(c["release_url"] + name, root / "assets" / name, 1024 * 1024)
    keyring = Path(c["signing_keyring"]).expanduser().resolve()
    require(keyring.is_file(), "Install the Ubuntu signing keyring; see docs/runbooks/02-provisioner.md")
    subprocess.run(["gpgv", "--keyring", str(keyring), str(root / "assets/SHA256SUMS.gpg"), str(root / "assets/SHA256SUMS")], check=True)
    wanted = expected_hash((root / "assets/SHA256SUMS").read_text(), c["iso_filename"])
    folder = root / "http/ubuntu"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    iso = folder / c["iso_filename"]
    if not iso.exists():
        projected = Path(cache).stat().st_size if cache else 6 * 1024**3
        require(shutil.disk_usage(root).free >= projected + 2 * 1024**3, "Insufficient space for ISO plus 2 GiB workstation reserve")
        if cache:
            source = Path(cache).expanduser().resolve()
            require(sha256(source) == wanted, "Cached ISO failed authenticated SHA-256")
            shutil.copyfile(source, iso)
        else:
            download(c["release_url"] + c["iso_filename"], iso, 6 * 1024**3)
    require(sha256(iso) == wanted, "ISO failed authenticated SHA-256; do not serve it")
    for name in ("vmlinuz", "initrd"):
        destination = folder / name
        require(not destination.exists(), "Kernel/initrd already exist; use check-assets to resume, or inspect before rebuilding")
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", str(iso), "-extract", "/casper/" + name, str(destination)], check=True)
    choices = {
        "shimx64.efi": ["/usr/lib/shim/shimx64.efi.signed", "/usr/lib/shim/shimx64.efi.signed.latest"],
        "grubx64.efi": ["/usr/lib/grub/x86_64-efi-signed/grubnetx64.efi.signed"],
    }
    for name, candidates in choices.items():
        source = next((Path(p) for p in candidates if Path(p).is_file()), None)
        require(source is not None, f"Install the signed Ubuntu loader package for {name}")
        destination = root / "tftp" / name
        shutil.copyfile(source, destination)
        # dnsmasq running as root serves only files with the other-read bit.
        destination.chmod(0o644)
    legacy = Path("/usr/lib/ipxe/undionly.kpxe")
    if legacy.is_file():
        destination = root / "tftp/undionly.kpxe"
        shutil.copyfile(legacy, destination)
        destination.chmod(0o644)
    paths = [iso, folder / "vmlinuz", folder / "initrd", *(root / "tftp" / name for name in choices)]
    if (root / "tftp/undionly.kpxe").is_file():
        paths.append(root / "tftp/undionly.kpxe")
    receipt = {"schema": 1, "signature_verified": True, "iso_sha256": wanted, "files": {str(p.relative_to(root)): sha256(p) for p in paths}}
    write_private(root / "reports/assets.json", json.dumps(receipt, indent=2) + "\n")
    run.data["assets_verified"] = True
    run.save()


def check(run):
    receipt = json.loads((run.root / "reports/assets.json").read_text())
    require(receipt.get("signature_verified") is True, "No authenticated asset receipt")
    for name, expected in receipt["files"].items():
        path = (run.root / name).resolve()
        require(path.is_relative_to(run.root), "Asset receipt path escapes this run")
        require(sha256(path) == expected, f"Boot asset changed: {name}")
    return receipt

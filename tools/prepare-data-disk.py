#!/usr/bin/env python3
"""Prepare ONE blank secondary disk. Read-only unless exact execute gates pass."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shuttle_setup.core import SetupError, require  # noqa: E402


def output(args):
    return subprocess.check_output(args, text=True).strip()


def secondary_disk(disks, serial, root_serial):
    require(serial != root_serial, "Secondary serial must differ from the system disk")
    matches = [disk for disk in disks if disk["type"] == "disk" and (disk.get("serial") or "").strip() == serial]
    require(len(matches) == 1, "Exactly one whole disk must match the secondary serial")
    disk = matches[0]
    require(not disk.get("children") and not any(disk.get("mountpoints") or []), "Secondary disk is partitioned or mounted; do not format it")
    require(int(disk["size"]) >= 32 * 1024**3, "Unexpectedly small secondary disk")
    return disk


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--machine-id", required=True)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--root-serial", required=True)
    parser.add_argument("--mount", default="/srv/bulk")
    parser.add_argument("--owner", default="shuttle")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--erase-serial")
    args = parser.parse_args(argv)
    require(re.fullmatch(r"[a-f0-9]{32}", args.machine_id), "Supply the recorded installed machine ID")
    require(Path("/etc/machine-id").read_text().strip() == args.machine_id, "Wrong machine")
    for serial in (args.serial, args.root_serial):
        require(re.fullmatch(r"[A-Za-z0-9_.:-]+", serial), "Use an exact stripped serial")
    mount = Path(args.mount)
    require(str(mount).startswith("/srv/") and len(mount.parts) == 3 and mount.name != "data", "Use a dedicated new /srv/NAME mount")
    require(not mount.is_symlink(), "Mount path cannot be a symlink")
    require(not mount.exists() or (mount.is_dir() and not any(mount.iterdir())), "Mount path is not empty")
    disks = json.loads(output(["lsblk", "--bytes", "--tree", "--json", "-o", "PATH,TYPE,SIZE,SERIAL,MOUNTPOINTS"]))["blockdevices"]
    disk = secondary_disk(disks, args.serial, args.root_serial)
    source = output(["findmnt", "-n", "-o", "SOURCE", "/"])
    roots = json.loads(output(["lsblk", "--inverse", "--tree", "--json", "-o", "NAME,TYPE,SERIAL", source]))["blockdevices"]

    def walk(items):
        for item in items:
            yield item
            yield from walk(item.get("children", []))

    root_serials = {(item.get("serial") or "").strip() for item in walk(roots) if item["type"] == "disk"}
    require(args.root_serial in root_serials, "Root-disk serial does not match the running system")
    require(args.serial not in root_serials, "Selected secondary disk backs the running root filesystem")
    require(not json.loads(output(["wipefs", "--json", "--no-act", disk["path"]]))["signatures"], "Disk contains signatures; preserve and inspect it")
    before = Path("/etc/fstab").read_text()
    require(not any(line.split()[1:2] == [str(mount)] for line in before.splitlines() if line.strip() and not line.lstrip().startswith("#")), "Mount already appears in fstab")
    print(json.dumps({"disk": disk, "mount": str(mount), "execute": args.execute}, indent=2), flush=True)
    if not args.execute:
        return
    require(os.geteuid() == 0, "Execute through sudo after reviewing the plan")
    require(args.erase_serial == args.serial, "Repeat the exact serial with --erase-serial")
    account = pwd.getpwnam(args.owner)
    require(output(["lsblk", "--nodeps", "--noheadings", "-o", "SERIAL", disk["path"]]).strip() == args.serial, "Device path was reassigned; inspect again")
    require(int(output(["blockdev", "--getsize64", disk["path"]])) == int(disk["size"]), "Disk capacity changed before execution")
    subprocess.run(["sfdisk", disk["path"]], input="label: gpt\nunit: sectors\n\nstart=2048, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4\n", text=True, check=True)
    subprocess.run(["partprobe", disk["path"]], check=True)
    subprocess.run(["udevadm", "settle", "--timeout=10"], check=True)
    part = Path(disk["path"] + ("p1" if disk["path"][-1].isdigit() else "1"))
    require(part.is_block_device(), "Partition did not appear; inspect rather than repeating the format")
    subprocess.run(["mkfs.ext4", "-m", "0", "-L", "shuttle-bulk", str(part)], check=True)
    uuid = output(["blkid", "-s", "UUID", "-o", "value", str(part)])
    require(re.fullmatch(r"[a-f0-9-]{36}", uuid), "Unexpected filesystem UUID")
    backup = Path("/etc/fstab.before-shuttle-" + uuid)
    with backup.open("x") as stream:
        stream.write(before)
    require(Path("/etc/fstab").read_text() == before, "fstab changed during preparation; inspect before continuing")
    line = f"UUID={uuid} {mount} ext4 defaults,noatime,data=journal,nofail,x-systemd.device-timeout=30s 0 2\n"
    Path("/etc/fstab").write_text(before.rstrip() + "\n" + line)
    mount.mkdir(mode=0o750, exist_ok=True)
    subprocess.run(["systemctl", "daemon-reload"], check=True)
    subprocess.run(["findmnt", "--verify", "--tab-file", "/etc/fstab"], check=True)
    subprocess.run(["mount", str(mount)], check=True)
    require(output(["findmnt", "-n", "-o", "UUID", "--target", str(mount)]) == uuid, "Mounted the wrong filesystem")
    os.chown(mount, account.pw_uid, account.pw_gid)
    mount.chmod(0o750)
    probe = """import os,pathlib,tempfile,sys
fd,name=tempfile.mkstemp(prefix='shuttle-check-',dir=sys.argv[1])
try:
 os.write(fd,b'shuttle-secondary-storage');os.fsync(fd);os.close(fd)
 assert pathlib.Path(name).read_bytes()==b'shuttle-secondary-storage'
finally:pathlib.Path(name).unlink(missing_ok=True)
"""
    subprocess.run(["runuser", "-u", args.owner, "--", "python3", "-c", probe, str(mount)], check=True)
    print(json.dumps({"verified_at": datetime.now(timezone.utc).isoformat(), "uuid": uuid, "mount": str(mount), "write_fsync_read_as_owner": True}))


if __name__ == "__main__":
    try:
        main()
    except (SetupError, OSError, subprocess.SubprocessError) as error:
        print("STOP:", error, file=sys.stderr)
        raise SystemExit(1)

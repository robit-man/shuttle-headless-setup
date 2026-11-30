# 06 — Add a secondary NVMe safely

## Hardware installation

The tested lower M.2 socket supported SATA only. A second NVMe remained
invisible until connected through a PCIe-to-NVMe adapter. Distinguish the
underside M.2 socket from the separate 2.5-inch SATA bay.

Gracefully power off and unplug before installing the adapter. Confirm fit,
protocol and available PCIe slot/lane/power requirements. Do not hot-plug the
internal drive. Boot the existing SSD without reinstalling Ubuntu.

```bash
cat /etc/machine-id
lsblk -b -o NAME,PATH,SIZE,TYPE,MODEL,SERIAL,FSTYPE,MOUNTPOINTS
lspci -nn | grep -i 'non-volatile\|nvme'
sudo nvme list                       # if nvme-cli is installed
ls -l /dev/disk/by-id/
```

Check **two controllers and two different short serials**, not merely two rows
for partitions. The device indices may swap. The hardware model string is not
unique. Inspect negotiated link speed/width when troubleshooting performance;
the recorded adapter link was PCIe 3.0 x4, not a universal promise for every slot.

## Plan one blank data disk

Copy this repository onto the installed server or run its tool from an approved
checkout there. The helper executes on the target itself and validates machine
identity. It never SSHes to an implicit destination.

```bash
sudo python3 tools/prepare-data-disk.py \
  --machine-id ACTUAL_MACHINE_ID \
  --root-serial ACTUAL_SYSTEM_DISK_SERIAL \
  --serial ACTUAL_NEW_DISK_SERIAL --mount /srv/bulk --owner shuttle
```

This is a read-only plan. The helper requires the running root disk to match,
the second serial to be different and unique, no child partitions, no mount,
no wipefs signatures, a plausible capacity and an empty dedicated mount path.
It intentionally does not support erasing a used secondary disk as a shortcut.

After approval of that exact blank serial:

```bash
sudo python3 tools/prepare-data-disk.py \
  --machine-id ACTUAL_MACHINE_ID \
  --root-serial ACTUAL_SYSTEM_DISK_SERIAL \
  --serial ACTUAL_NEW_DISK_SERIAL --mount /srv/bulk --owner shuttle \
  --execute --erase-serial ACTUAL_NEW_DISK_SERIAL
```

It creates one GPT/Linux partition, formats ext4, preserves a specific fstab
backup, mounts by UUID, grants the requested owner access and tests
write/fsync/read as that owner. Data reserved blocks are zero; root reservations
are untouched. The default `data=journal` trades write throughput for additional
data journaling. Assess that policy for the eventual workload.

A failure after partitioning/formatting leaves state for diagnosis; a repeat
will refuse the nonblank disk. Inspect its UUID, fstab backup and exact failed
step. Do not remove signatures or reformat to make a retry pass.

## Service mount ordering

`nofail` prevents a missing data drive from blocking OS boot. It does **not**
make an application safe to start with an empty directory on the root SSD.
For each application that needs the disks, add a reviewed drop-in:

```ini
[Unit]
RequiresMountsFor=/srv/data /srv/bulk

[Service]
ExecStartPre=/usr/bin/mountpoint -q /srv/bulk
```

Reload systemd and restart only affected services in a planned window. If a
shared container daemon is involved, inventory its other consumers first.
Bind mounts must also have explicit dependencies on their source mount.
Keep staging and final directories on one filesystem if promotion uses atomic
rename; cross-device rename is not atomic.

## Verification

Record the actual new UUID, serial, fstab backup, mount options and available
space. Validate fstab, then perform a controlled reboot and verify both UUIDs
and required service ordering. Report any reboot verification not performed.

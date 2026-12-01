# 04 — Approve exactly one disk and install

## Preconditions

The installer is paused, its SSH identity is pinned, the inventory is fresh,
and the target booted in UEFI mode. Confirm which disk the user authorized.

There are three disk identifiers to keep separate:

1. **Device path**, such as `/dev/nvme1n1`: ephemeral, never a durable identity.
2. **Short hardware serial**: stripped of NVMe sysfs padding; use for operator
   confirmation and the command's repeated serial guard.
3. **udev `ID_SERIAL`**: the value observed on this boot, potentially including
   vendor/model text and an NVMe namespace suffix. Use it for autoinstall matching.

Do not manufacture the third value by concatenating strings or copy it from
another machine. The package records both serial forms from real inventory.

## Read-only plan

```bash
./shuttle inspect
./shuttle plan --disk-serial ACTUAL_SHORT_SERIAL
```

The plan rejects duplicate/missing serials, unknown udev identity, an undersized
disk, mounted filesystems, non-UEFI boot and existing signatures/partitions.
It shows the selected disk and its measured capacity. The approved disk gets
a 1 GiB EFI partition and an ext4 root partition that fills the rest of the
disk. The Ubuntu installer sizes any swap file. The plan checks that the disk
can fit the EFI partition and Ubuntu's [minimum ISO installation storage](https://ubuntu.com/server/docs/reference/installation/system-requirements/).

If there is existing data, explain the exact erase impact and obtain explicit
approval before adding `--allow-existing-data`. That flag never permits a
mounted target. Another SSD of the same model is not an interchangeable target.

## Release the pause

After recording target-specific authorization:

```bash
./shuttle install --disk-serial ACTUAL_SHORT_SERIAL \
  --execute --erase-serial ACTUAL_SHORT_SERIAL
```

Without `--execute`, `install` only prints the plan. Execution refreshes the
inventory, compares the boot ID and complete selected disk record, and sends
the final cloud-config plus a one-use approval to the live environment. The
target rechecks the serial/size/udev identity and configuration hash before
releasing the early-command pause. Subiquity re-reads `/autoinstall.yaml` after
early commands, as documented by Canonical.

The password is generated locally; only its SHA-512 hash is in the seed. The
installed account has password SSH enabled through a user-specific Match block.

## Observe and resume without replay

Use the per-run installer key and known-host file to inspect, when still alive:

```bash
ssh -i .state/private/installer_key -o IdentitiesOnly=yes \
  -o UserKnownHostsFile=.state/private/installer_known_hosts \
  -o StrictHostKeyChecking=yes root@192.168.77.2 \
  'tail -n 40 /var/log/installer/subiquity-server-debug.log'
```

Keep logs private: installer logs can contain identity configuration. Read only
the relevant bounded portions; do not upload raw logs to GitHub.

If approval's SSH response is lost, the outcome is **unknown**. The local
`approval_sent` flag deliberately prevents automatic replay. Inspect the marker,
installer logs and disk state. Do not clear the flag simply to retry a wipe.
An ordinary reboot back into the inspection seed must pause again, not silently
erase the now-installed drive.

Wait for installation and SSD boot, then continue with runbook 05. Do not mark
success because the ISO transferred, disk bytes appeared, or an SSH port opened.

# Recorded physical setup: October 2026

This is a sanitized report of the original setup, reconstructed from its local
runbook and recorded verification. It is not a claim that the public package
was physically re-run in November. The machine had moved elsewhere before
publication, so no new live interrogation was used to produce this package.

## Reference hardware

| Item | Recorded observation |
| --- | --- |
| Chassis | Shuttle XPC XH510G2 |
| Board/firmware | XH510G shared board; BIOS 1.05 |
| Processor | Intel Core i3-10105F, 4 cores / 8 threads |
| Memory | 64 GB |
| Ethernet | Intel wired Gigabit Ethernet; 1 Gb/s full-duplex observed |
| Initial storage | One visible Samsung SSD 980 NVMe, nominal 1 TB |
| Additional storage | Second Samsung 980, nominal 1 TB, became visible through a PCIe NVMe adapter |
| Console constraints | No usable motherboard video; keyboard and Ethernet available |
| Provisioner topology | Workstation Internet over Wi-Fi, target on a dedicated USB Ethernet cable |

Actual MACs, drive serials, filesystem UUIDs, machine IDs, personal paths,
passwords, keys, addresses and raw logs are deliberately omitted. They are
per-machine inputs, not defaults for another setup.

## What succeeded

On October 16, firmware emitted real UEFI PXE DHCP requests after LAN Boot ROM
was enabled. The measured MAC corrected an earlier transcription error. Signed
shim/network GRUB delivered the Ubuntu installer over the isolated cable.
The [recovered conversation procedure](../runbooks/00-keyboard-only-bootstrap.md)
now preserves the exact successful keyboard sequence and the subsequent
server-correction/restart/SSH transition, with UTC timestamps.

Ubuntu Server **24.04.5 LTS** was installed on the explicitly approved visible
NVMe. Recorded ISO SHA-256:

```text
97f3d7ffb032c3eb3b23d2c8be9cc76e60c2c1f2c0146ba5ba9fe01cafae0fd8
```

The checksum list's signature was verified before using that image. The kernel,
initrd and installer source metadata were extracted from it. The historical
seed passed the official Subiquity schema, HTTP asset responses/content lengths
were checked, and actual TFTP transfers matched local bytes.

Recorded installed state:

- Ubuntu 24.04.5; kernel `6.8.0-147-generic`.
- GPT with 1 GiB EFI, 128 GiB ext4 root, a separate approximately 802.5 GiB data
  partition, and a 4 GiB swap file. See [the current install procedure](../runbooks/04-install.md)
  for the layout used on new installations.
- Approximately 789 GiB available on the new data filesystem after overhead;
  zero reserved blocks applied only to data.
- User write/fsync/read verification passed.
- SSD UEFI boot/current entry and SSD-before-PXE order were checked.
- SSH worked on the direct cable, then again after moving to the router/switch
  while the workstation stayed on Wi-Fi. The installed host key was pinned.
- No failed systemd units at the installation checkpoint. Security updates
  completed. Owned DHCP/HTTP/capture services and exact NAT rules were removed.

The second NVMe was initially in the underside SATA-only M.2 socket and did not
enumerate. On October 17, after a graceful shutdown and adapter installation,
both controllers/drives were detected. Device indices had swapped. The new
blank disk was verified by serial and size before GPT/ext4 preparation, mounted
by UUID, and passed a user write/fsync/read test. Mount dependencies were added
for dependent services. A subsequent complete reboot qualification of that
generalized mount procedure is not asserted here.

On October 20, the owner explicitly requested password SSH for another client.
A fresh random password was set, a user-specific SSH Match block was validated,
the daemon was reloaded, and a **separate password-only SSH connection with
public-key authentication disabled passed**, including sudo access. The owner
received the username, password and SSH command privately.

## Lessons retained

1. F-series CPU video capability explained why motherboard video was absent.
2. Keyboard lights and link lights were not proof of PXE. Several blind boot
   menu trials failed; actual packets were the successful milestone.
3. The incorrect supplied MAC mattered to a known-client-only DHCP server.
4. Underside M.2 SATA support was separate from the 2.5-inch SATA bay and did not
   imply NVMe support.
5. Short/padded serials and udev serials differed; exact matching was necessary.
6. New PCIe hardware changed NVMe numbering; UUID/serial references survived.
7. The installed system regenerated its SSH host key at first boot.
8. A key path on one workstation was not a usable handoff to another machine;
   tested username/password access was required.

Application deployments and their status are outside this repository. No
application data or private deployment implementation was copied into it.

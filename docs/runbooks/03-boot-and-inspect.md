# 03 — Boot once, observe, and inspect

## Packet milestones

Watch bounded traffic and the two service logs while the owner powers on:

```bash
sudo timeout 90 tcpdump -ni ACTUAL_PXE_NIC -c 200 -e \
  'arp or udp port 67 or udp port 68 or udp port 69 or tcp port 8089'
sudo journalctl --namespace=shuttle-setup -u shuttle-pxe-RUNPREFIX-dhcp -n 30 --no-pager
sudo journalctl --namespace=shuttle-setup -u shuttle-pxe-RUNPREFIX-http -n 30 --no-pager
```

Expect: firmware DHCP → correct architecture/boot filename → TFTP shim/GRUB →
HTTP kernel/initrd/ISO → NoCloud seed → inventory POST. A multi-gigabyte ISO can
take time to load into RAM. Report the current milestone instead of treating
every silent interval as a failed boot.

UEFI uses signed shim and network GRUB. Legacy uses `undionly.kpxe`, followed by
an iPXE-specific HTTP boot filename. Detecting iPXE prevents chainloading loops.
The final disk-install guard requires UEFI even if legacy inspection works.
The tested kernel arguments retain `cloud-config-url=/dev/null` separately from
the NoCloud datasource so the ISO URL is not also used as a cloud-config URL.

## Headless firmware branch

If no requests arrive, verify the link, interface and bounded capture first.
Use `HARDWARE.md` for the actual firmware settings. A boot-menu key can request
the menu; an unobserved Enter/arrow sequence does not prove which entry ran.

Follow [runbook 00](00-keyboard-only-bootstrap.md) for the recovered keyboard-only
bootstrap. It preserves the exact successful Delete/arrow/`+`/F4 sequence, its
firmware assumptions, failed F7/F11 attempts, observed PXE milestones and the
subsequent Ctrl+Alt+Delete retry. Once packets appear, stop BIOS navigation and
finish the server/SSH steps. If the firmware state/layout cannot be justified,
use a suitable console instead of assuming Ethernet supplies BIOS control.

## Inspect the paused installer

`early.sh` verifies the target MAC, starts temporary key-only root SSH, reports
disk/controller information, then waits for an approval marker before returning
to Subiquity. A failed download or guard aborts the early command. No target disk
is authorized by the inspection seed.

```bash
cat .state/reports/installer.json
./shuttle scan --host 192.168.77.2
./shuttle trust --kind installer --host 192.168.77.2 --fingerprint SHA256:ACTUAL_FINGERPRINT
./shuttle inspect
```

Correlate the fingerprint with the inventory and the observed physical-link MAC.
The initial physical isolation is the bootstrap trust boundary; DHCP/MAC and an
HTTP report are not cryptographic hardware attestation. If the link is not
trusted, obtain the host fingerprint through a trusted console/channel before
continuing. Never use `StrictHostKeyChecking=no` as a workaround.

`inspect` refreshes the private report through pinned SSH. Confirm:

- UEFI mode and boot ID.
- Every whole disk, controller, model, size, stripped short serial and exact
  udev `ID_SERIAL`.
- Partitions/signatures and mount state, including child partitions.
- Which disk is authorized and which disks must remain untouched.

The live SSH key and the installed system's host key are different identities.
Do not add the live key to a permanent global known-host entry for the new OS.

## Verification

The inventory report must match this run's ID/MAC, and pinned SSH must return a
fresh boot/disk report. If only one controller appears, investigate the socket
protocol before trying destructive storage or PCIe tuning commands.

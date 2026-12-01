# Troubleshooting by observed milestone

Change one condition at a time. Capture a bounded observation before asking the
owner for another power cycle. Do not interpret lights or assumed menu entries
as a software milestone.

| Symptom | Inspect | Bounded next action |
| --- | --- | --- |
| No motherboard video | Exact CPU suffix and graphics capability | F-series requires a suitable graphics path; another board port will not add a GPU |
| USB Ethernet device missing after plug-in | `lsusb`, kernel log, `ip -br link` | Try a different rear data port on the workstation after enumeration error `-71`; confirm the interface and carrier |
| Link LEDs but no DHCP | NIC carrier/RX counters, bounded `tcpdump`, correct cable | Validate capture/server, then firmware LAN Boot ROM; no blind repeated reboot loop |
| DHCP packet received on interface which has no address | Dedicated NIC address and NetworkManager carrier state | Reactivate the run's exact profile and confirm it retains its static address across a link reset before retrying |
| DHCP ignored | On-wire MAC vs configured MAC | Correct the measured MAC and re-render before the next boot |
| UEFI requests wrong filename | DHCP option 93, server logs | Match architectures 7/9 and return signed shim, not legacy iPXE |
| TFTP Access Violation for boot files | File modes and TFTP server log | Root-run dnsmasq needs other-read on the exact served boot files |
| shim loads but GRUB not found | TFTP filenames/requests and file bytes | Keep signed network GRUB as adjacent `grubx64.efi`; check `grub/grub.cfg` |
| Secure Boot rejects loader | Signed package provenance, current firmware/SBAT behavior | Use appropriate updated distribution-signed loaders; do not disable trust checks blindly |
| Legacy chainloading repeats | iPXE option 175/user class and boot filename | Return HTTP `boot.ipxe` to iPXE clients, loader only to firmware |
| ISO loads but seed not read | HTTP GET paths and kernel datasource argument | NoCloud seed URL must end in `/`; GRUB and iPXE semicolons are escaped differently |
| No installer inventory | Early-command errors, target MAC, HTTP POST endpoint | An early error must stop the install; repair it before another attempt |
| Installer SSH refused | Live `sshd`, key-only account, correct IP and pinned key | Use this run's installer key, not the installed username/password |
| Plan cannot find an SSD | `lsblk --tree`, `lspci`, slot protocol | A SATA-only underside M.2 cannot enumerate NVMe; inspect adapter compatibility |
| Disk selection fails | Short serial padding vs full udev `ID_SERIAL` | Strip the short serial and use the actual measured udev value; never guess `_1` |
| Boot changed NVMe indices | Compare both serials and filesystem UUIDs | Update observations, not serial guards; never select an index by habit |
| Installer cannot reach apt | Default route, target DHCP router/DNS, exact NAT counters | Repair forwarding for the single direct-link target without changing Wi-Fi |
| Fresh OS changes host key | Same physical MAC plus observed installed key | Pin a separate installed identity; never disable strict checking globally |
| SSH still demands a key | `sshd -T -C user=...,host=...,addr=...` | Check global/Match ordering, authentication methods, and password-only test |
| Address stops working after moving cable | Router's DHCP lease for the observed MAC | Pin the same installed fingerprint at the new LAN IP; verify machine ID |
| Secondary mount missing on reboot | UUID, fstab, systemd mount dependencies | Keep dependent applications stopped until their expected filesystem is mounted |

## Useful bounded checks

```bash
ip -s link show dev ACTUAL_PXE_NIC
sudo timeout 60 tcpdump -ni ACTUAL_PXE_NIC -c 100 -e 'arp or udp port 67 or 68 or 69'
sudo journalctl --namespace=shuttle-setup -u ACTUAL_DHCP_UNIT -n 40 --no-pager
sudo journalctl --namespace=shuttle-setup -u ACTUAL_HTTP_UNIT -n 40 --no-pager
sudo journalctl -u ssh.service -n 30 --no-pager
sudo efibootmgr -v
lsblk --tree -b -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL,FSTYPE,MOUNTPOINTS
```

Do not publish raw inventory or installation logs. For diagnostics that use
carriage-return progress, split records before taking a short tail; a single
rsync/download journal record can otherwise be enormous.

## Interrupted asset preparation

Stop the owned boot services before changing served files. A retained
`assets/NAME.download` is not eligible for serving. Inspect that exact file,
remove it only if it is this run's failed download, and retry. If extraction
stopped after creating one of `http/ubuntu/vmlinuz` or `initrd`, validate the ISO
first, then remove only those exact generated extraction outputs and rerun
`fetch`. Do not delete the private password, run state or unrelated ISO caches.

On a run prepared with earlier tools, stop the provisioner and re-render to
pick up the current startup scripts. For a TFTP `Permission denied` on an
already verified boot asset, set mode 644 on the exact served files
`tftp/shimx64.efi`, `tftp/grubx64.efi`, and `tftp/grub/grub.cfg` under the
private run directory. Apply the same mode to `tftp/undionly.kpxe` if present.
Verify the file bytes over TFTP after restart. Keep the run tree at mode 700
and secret files at mode 600.

## Stop conditions

If a paused live installer reboots before approval, its RAM-only host key may
change. Preserve the previous run, confirm no installation approval executed,
and establish the new boot identity through the trusted direct link. A new
private run/inspection seed is preferable to silently replacing an old pin.

An unknown identity, mounted disk, ambiguous serial, untrusted host-key change,
invalid image signature, changed inventory or uncertain erase request stops
execution. Report the exact blocker and preserve evidence. The remedy is a
new observation or corrected plan, not a weakened guard.

If the BIOS cannot start PXE and there is no working OS/console path, state the
physical prerequisite plainly. Do not claim that DHCP can configure firmware,
that every rear connector is a live console, or that an untested arrow sequence
will safely fix the machine.

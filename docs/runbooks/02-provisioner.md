# 02 — Prepare an isolated provisioning workstation

These commands run on the **workstation**, not the Shuttle. The supported
operator platform is Ubuntu with NetworkManager and systemd.

## Prerequisites

```bash
sudo apt-get update
sudo apt-get install python3 openssl openssh-client sshpass curl gpgv ubuntu-keyring \
  xorriso dnsmasq-base ipxe shim-signed grub-efi-amd64-signed \
  network-manager iproute2 iptables tcpdump
./shuttle doctor
```

Installing packages is distinct from enabling a system-wide dnsmasq service.
Check for conflicting UDP 67/69 or TCP 8089 listeners before proceeding.

## Authenticate the image

```bash
./shuttle fetch
# Or verify and copy an existing ISO, never an arbitrary unverified image:
# ./shuttle fetch --iso-cache /path/to/ubuntu-24.04.5-live-server-amd64.iso
./shuttle render
./shuttle check-assets
```

The downloader verifies `SHA256SUMS.gpg` using the configured trusted Ubuntu
keyring, then the selected ISO's digest. An unsigned checksum alone is not the
same check. Kernel and initrd are extracted from that verified ISO. The signed
shim and signed network GRUB are copied from installed Ubuntu packages; legacy
`undionly.kpxe` is optional and comes from the distribution's iPXE package.

If the local archive keyring lacks the Ubuntu CD-image signing key, follow
[Ubuntu's image verification guide](https://ubuntu.com/tutorials/how-to-verify-ubuntu)
to obtain a separate trusted keyring and verify its full fingerprint through an
official channel. Set `signing_keyring` before initializing the run. Do not
accept an unknown key or use `--ignore` to bypass signature errors.

Downloads and extracted binaries stay private/ignored. After a partial failure,
inspect the exact `.download` or extracted file. Do not wipe an entire cache or
regenerate a served kernel while the target is booting. Asset receipts detect
changed files. See troubleshooting for a bounded fetch recovery.

## Review and start the network

```bash
cat /proc/sys/net/ipv4/ip_forward
ip -4 route show default
sudo ss -ulpn
sudo ss -tlpn
cat .state/carrier.conf
cat .state/network-up.sh
cat .state/network-down.sh
```

The generated setup:

- Creates one named non-autoconnect NetworkManager profile on the dedicated
  NIC, with a static address and `never-default`. A run-owned setting under
  `/run/NetworkManager/conf.d` keeps that address through a carrier reset on the
  exact provisioning NIC. Cleanup removes the setting and reloads NetworkManager's
  configuration.
- Starts known-MAC-only DHCP/TFTP and an HTTP server bound to the provisioning
  address. It is still a DHCP authority: **use a direct cable only**.
- Installs three exact NAT/FORWARD rules, scoped to the one target `/32`, the
  two interfaces and this run's unique comment.
- Uses separate bounded systemd units (8-hour runtime, memory/CPU/task caps)
  and a 128 MiB/7-day `shuttle-setup` journal namespace.

If forwarding is 0, first record it in private notes and inspect existing
router/container/VPN use. If enabling forwarding is within the authorized setup,
explicitly run `sudo sysctl -w net.ipv4.ip_forward=1`. The generated script
refuses to silently change this global setting. Cleanup will not reset it
while an unrelated routing service might need it.

```bash
bash .state/network-up.sh --isolated-link-confirmed
```

An interrupted setup may leave **owned** state; the `network-started` marker
prevents duplicate startup. Inspect and run the exact cleanup script before
retrying. Never flush iptables, reload UFW to fix Docker, or delete unrelated
NetworkManager profiles.

If a workstation firewall blocks the dedicated link, inspect its active policy
and add only interface-scoped UDP 67/69 (including TFTP reply traffic) and TCP
8089 access as required. Record exact additions for exact removal. Firewall
implementations differ; no broad automatic UFW change is supplied.

## Verify before asking the Shuttle to load the installer

The first keyboard attempt in [runbook 00](00-keyboard-only-bootstrap.md) can
establish that the Shuttle sends PXE requests before these services are ready.
Check the services here before the boot that will load the installer.

Read the generated run ID with `./shuttle status`. Use its unit prefix:

```bash
sudo systemctl status shuttle-pxe-RUNPREFIX-dhcp shuttle-pxe-RUNPREFIX-http
sudo journalctl --namespace=shuttle-setup -u shuttle-pxe-RUNPREFIX-dhcp -n 30 --no-pager
curl -fsSI --retry 5 --retry-connrefused http://SERVER_IP:8089/ubuntu/vmlinuz
curl -fsSI --retry 5 --retry-connrefused http://SERVER_IP:8089/ubuntu/initrd
ip -4 route get 1.1.1.1
ip -4 -br address show dev ACTUAL_PXE_NIC
```

The default Internet route must remain the original uplink. Before requesting
a PXE retry, verify that the provisioner's static address is still assigned and
compare the files returned by TFTP with the local copies:

```bash
(
  set -e -o pipefail
  for asset in shimx64.efi grubx64.efi grub/grub.cfg; do
    curl -fsS --max-time 6 "tftp://SERVER_IP/$asset" | cmp - ".state/tftp/$asset"
  done
)
```

Root-run dnsmasq requires the other-read bit on each TFTP file. The generated
boot files use mode 644 within the mode-700 private run tree. Keep the installer
seed, keys and credentials private. See [troubleshooting](../TROUBLESHOOTING.md)
for runs prepared with earlier tools.

This kit deliberately omits shared-LAN DHCP/ProxyDHCP automation. Use a
dedicated provisioning VLAN/cable or an operator-managed existing PXE authority.

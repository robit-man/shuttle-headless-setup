# Verification and evidence boundaries

## Physical setup records

`evidence/HISTORICAL-SUCCESS.md` records the original physical installation and
password-login success on an XH510G2. It comes from dated local notes.

On 2026-11-30, an XH410G completed UEFI PXE and an Ubuntu Server 24.04.5 install
with a temporary PCIe graphics card. The screen exposed a disabled LAN Boot ROM
after an unverified keyboard attempt. Once it was enabled, the installer
reached pinned SSH and waited for approval of the observed SSD. The resulting
system booted from that SSD with EFI and a root partition filling the remaining
space. Password-only SSH, sudo, and home-directory write/fsync/read passed.

The workstation needed a rear USB data port to enumerate its Realtek Ethernet
adapter, an interface-scoped NetworkManager setting to retain the PXE address,
and mode 644 on the exact TFTP boot files. The headless Relay package needed
recovery from its optional tray restart failure before provisioning completed.
After reboot and the move to the regular LAN, password SSH identified the same
system and a browser login succeeded through the same Relay key. The newer
generated-script changes encode the manually verified fixes and are covered by
local tests. The physical run used the manual fixes.

The package refactors those procedures into configurable tools. Passing their
automated checks establishes program behavior and generated-config validity;
it cannot establish that a particular BIOS has PXE enabled, that another board
revision wires its M.2 slots identically, or that a new physical machine boots.
The [publication check record](evidence/PACKAGE-CHECKS.md) lists the checks run.

## Package release gate

Run `tools/check.py` using the development environment in `CONTRIBUTING.md`.
It checks syntax, style, tests, local documentation links, publication exclusions
and generated inspection/final configurations against a hash-pinned official
Subiquity schema. The schema is downloaded from a pinned Canonical commit for
validation; it is not bundled as third-party source code.

Tests cover identity/serial selection, mounted and used disk rejection, NVMe
number changes, padded serials, stale inventory, uncertain-approval replay
prevention, per-run credentials, password transport without command-line
disclosure, host pin changes, HTTP path/symlink escape, oversized/wrong-target
inventory reports, GRUB/iPXE datasource syntax and generated shell/dnsmasq
syntax. No test formats a physical disk, changes a host network profile, contacts
the original Shuttle or resets an account on a real host.

CI performs the same checks, builds the Python distribution, installs its wheel
into a fresh environment, and checks the installed CLI entry point. Network
access is needed for pinned dependencies and the schema, not a live Shuttle.

## Each real setup has its own gate

The operator/agent must record the actual observations in private state:

| Gate | Evidence required |
| --- | --- |
| Provisioner | Correct NIC, route, isolated topology, tool availability |
| Boot assets | Valid signed checksums, ISO hash, extracted asset receipts |
| PXE | On-wire MAC/architecture, actual TFTP and HTTP milestones |
| Live inspection | Pinned live SSH, fresh boot ID, disk/controller inventory |
| Disk approval | Exact short and udev serial, size, signatures/mounts, user scope |
| SSD boot | Expected physical root disk, UEFI mode, actual boot entry/order |
| Login | Password-only SSH and password sudo from a separate client session |
| Storage | Actual capacity, correct mounts, and operator home write/fsync/read |
| LAN handoff | Measured current address, same installed key/machine ID |
| Required Relay setup | Upstream installer, non-root owner, startup enabled, same ready key after the LAN move, browser login result |
| Cleanup | Owned services, rules, profile and carrier setting gone; original Internet route healthy |

`./shuttle credentials` enforces a recent successful verification. The final
boot-order and post-cleanup reboot observations remain an operator gate in the
runbook; do not substitute a green software test for that physical check.
The required headless Relay install/readiness and inclusion of its produced key
are also agent/runbook completion gates. The base CLI does not automate those
steps. The physical Relay and browser checks above were performed on the
XH410G.

## Bounds

Boot units have an eight-hour runtime, memory/CPU/task limits, and a bounded
journal namespace. Inventory POSTs are capped at 128 KiB, overwrite one private
report, and require the expected direct-link source address and MAC. Static HTTP
cannot list directories or serve paths/symlinks outside its boot root.

The bootstrap cable is a physical trust assumption, not a hardware-attestation
protocol. Legacy boot is available for inspection, while destructive install
is UEFI-only. There is no unattended firmware update, shared-LAN DHCP server,
router reconfiguration or automatic adoption of an unknown host key.

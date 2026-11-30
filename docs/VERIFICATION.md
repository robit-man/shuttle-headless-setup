# Verification and evidence boundaries

## Physical history versus the packaged tools

`evidence/HISTORICAL-SUCCESS.md` records the original physical installation and
password-login success. It comes from dated local notes. The box was elsewhere
when this public package was assembled; there is no claim of a new hardware run.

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
| Storage | Correct mount and operator write/fsync/read |
| LAN handoff | Measured current address, same installed key/machine ID |
| Required Relay setup | Upstream headless install on the Shuttle, expected non-root owner, ready Relay, actual key retained privately |
| Cleanup | Owned services/rules/profile gone; original Internet route healthy |

`./shuttle credentials` enforces a recent successful verification. The final
boot-order and post-cleanup reboot observations remain an operator gate in the
runbook; do not substitute a green software test for that physical check.
The required headless Relay install/readiness and inclusion of its produced key
are also agent/runbook completion gates. The base CLI does not automate those
steps. No new physical Relay install or end-to-end Relay login is claimed by
this package's tests.

## Bounds

Boot units have an eight-hour runtime, memory/CPU/task limits, and a bounded
journal namespace. Inventory POSTs are capped at 128 KiB, overwrite one private
report, and require the expected direct-link source address and MAC. Static HTTP
cannot list directories or serve paths/symlinks outside its boot root.

The bootstrap cable is a physical trust assumption, not a hardware-attestation
protocol. Legacy boot is available for inspection, while destructive install
is UEFI-only. There is no unattended firmware update, shared-LAN DHCP server,
router reconfiguration or automatic adoption of an unknown host key.

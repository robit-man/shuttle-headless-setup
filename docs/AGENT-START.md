# Agent startup and resume

The owner may have only a keyboard and Ethernet. They should not need to repeat
the prior conversation or supply a display that their CPU cannot drive.

## Establish these facts once

1. Model, board/firmware revision if known, CPU model, installed RAM and disks.
2. Does any OS already boot? Is there an existing SSH login? Preserve existing
   data unless a specific installation/erase is authorized.
3. Physical access: power, Ethernet, keyboard, temporary graphics card/console if
   firmware access becomes necessary. Do not assume remote BIOS management.
4. Workstation uplink, dedicated Ethernet NIC, observed target MAC, isolated
   subnet, selected Ubuntu release and desired username/hostname.
5. Disk intent: which short serial is authorized for Ubuntu? Which other disks
   must remain untouched? Obtain the actual inventory before proposing a wipe.

Ask only for missing facts, and continue read-only work while awaiting answers.
Do not ask again for an action the user has already authorized.

## Phase map

| State | Inspect | Next action | Boundary |
| --- | --- | --- | --- |
| Existing OS reachable | Current login and hardware | Recover/configure SSH; runbook 05 | No reinstall implied |
| No run directory | Interfaces/routes and equipment | Edit `site.json`, doctor, init | Local private files only |
| Initialized | `./shuttle status` | Fetch and render | No target disk changes |
| Boot services started | DHCP/TFTP/HTTP logs | One observed boot attempt | Dedicated cable only |
| Inventory received | Report, MAC, host fingerprint | Pin live key and inspect | Live environment only |
| Disk uniquely identified | Plan, size, signatures, udev ID | Obtain/record exact erase approval | Destructive gate |
| Installation requested | Target installer logs | Wait for SSD boot | Never replay uncertain approval |
| SSD boots | New key, expected disk/MAC | Pin installed key; verify | Password-only login must work |
| Verified | Health and storage results | Move to LAN, verify again, clean up | Current LAN IP is measured |
| Post-install Relay | Runbook 07; upstream headless installer | Install on Shuttle; verify per-user Relay/key | No desktop required; keep its identity private |
| Finished | Fresh system verification and ready Relay | `./shuttle credentials` plus actual Relay key; private final response | Give both access methods |

## Reading sequence

Read `HARDWARE.md` and runbook 00's keyboard-only bootstrap before requesting
physical actions. Prepare discovery/services through 01–02 before executing
the keyboard sequence, then continue with 03–05 and the required headless Relay
procedure in 07. Use runbook 06 only if adding a second drive.
`TROUBLESHOOTING.md` gives bounded observations when a milestone fails.
`SOURCES.md` links the official material and marks vendor-specific facts.

## Private state

Default `.state/` is mode 700. It holds run/config identity, freshly generated
credentials, a temporary installer key, distinct known-host files, boot assets,
the inventory and the verification report. `site.json` is also ignored.

Resume this state; do not run `init` again. If a config must change, determine
whether it changes target identity or merely a destination IP. Identity changes
need a distinct run directory; do not bypass the digest guard. LAN migration
uses `--host NEW_IP` and keeps the existing machine/host-key identity.

No private state belongs in GitHub. Handoff the password and produced Relay key
privately to the owner, who should retain them in their password manager before
retiring temporary handoff copies. Preserve the Shuttle's persistent Relay identity.

## Completion checklist

- The selected disk serial and machine ID match the installed SSD system.
- UEFI disk boot is verified, and Ubuntu's SSD entry precedes PXE as intended.
- Password-only SSH works from a client with public-key authentication disabled.
- The account can use sudo with its password and write/fsync/read `/srv/data`.
- Networking, storage, SSH and systemd health checks pass; failures are explained
  and resolved rather than hidden.
- The normal-LAN DHCP address and installed host key are verified after moving.
- Only owned PXE/NAT/profile changes are removed; Wi-Fi still supplies Internet.
- The upstream headless package is installed on the Shuttle, its per-user Relay
  is ready, and the actual produced Relay key is retained privately.
- The user receives actual `ssh USER@IP`, username, fresh password, verified
  fingerprint, TTY URL and **Relay key** together, including on the first run.

Scope covers OS setup and this required remote-access service. Do not extend
it into unrelated application deployments or production-data copies.

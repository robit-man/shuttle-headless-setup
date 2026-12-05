# Agent startup and resume

The owner may have only a keyboard and Ethernet. They should not need to repeat
the prior conversation or supply a display that their CPU cannot drive.

## Keyboard first when the Shuttle is unreachable

If the owner tells you that firmware keyboard input is required to make the
Shuttle visible on Ethernet, start with [runbook 00](runbooks/00-keyboard-only-bootstrap.md).
Use the model and MAC they supplied, confirm the cable path if needed, and give
the keyboard steps for that model. A label MAC written as 12 hex digits can be
read as six pairs, for example `021122334455` becomes `02:11:22:33:44:55`.

You can watch the dedicated cable for DHCP/PXE during the first keyboard attempt
even when the boot server is not ready. Once the owner has done the sequence and
you see traffic, stop BIOS navigation. Complete server preparation in runbook 02
and make one ordinary restart if the initial PXE attempt timed out. Continue
with [runbook 01](runbooks/01-discovery.md) if the traffic points to an existing OS.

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
| Keyboard input required for Ethernet | Model, applicable firmware procedure, direct cable | Start at runbook 00 and watch for DHCP/PXE | Confirm the firmware layout before saving changes |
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
| Node.js tooling on a new install | [Runbook 05](runbooks/05-first-login-and-handoff.md#install-nodejs-and-npm) | Install nvm, Node.js 24.x at or above `24.14.0`, and compatible npm as the Shuttle user | Verify the pinned version in a fresh SSH session |
| Default tools on a new install | [Runbook 05](runbooks/05-first-login-and-handoff.md#install-default-tools) | Install the Quick Tunnel npm CLI, Docker Engine and `btop` | Verify CLI versions and the running Docker daemon |
| Finished | Fresh system verification and ready Relay | `./shuttle credentials` plus actual Relay key; private final response | Give both access methods |

## Reading sequence

Read [HARDWARE.md](HARDWARE.md) and runbook 00 before requesting physical actions.
Start at 00 when firmware input is needed for Ethernet. Use 01–02 for discovery
and verified boot services, then 03–05 for inspection and installation and 07
for the required headless Relay. Use runbook 06 only if adding a second drive.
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
- The account can use sudo and write/fsync/read in its home directory. The
  verification report records measured filesystem capacity.
- On a new install, the verified Shuttle account can run
  `sudo -k -n /usr/bin/id -u` and get `0` without a prompt.
- Networking, storage, SSH and systemd health checks pass; failures are explained
  and resolved rather than hidden.
- The normal-LAN DHCP address and installed host key are verified after moving.
- Only owned PXE/NAT/profile changes are removed; Wi-Fi still supplies Internet.
- The upstream headless package is installed on the Shuttle, its per-user Relay
  is ready, and the actual produced Relay key is retained privately.
- On a new install, a fresh SSH session as the Shuttle user loads nvm and uses
  the pinned Node.js 24.x release at or above `24.14.0` and its compatible npm.
- On a new install, `quick-tunnel --version` and `btop --version` succeed and
  `sudo docker version` reaches the local Docker daemon, which starts at boot.
- The user receives actual `ssh USER@IP`, username, fresh password, verified
  fingerprint, TTY URL and **Relay key** together, including on the first run.
- The owner receives the verified [equipment label](runbooks/05-first-login-and-handoff.md#equipment-label)
  privately and is asked whether they are satisfied with it or want changes.

Scope covers OS setup, required remote access, default tools and the owner
handoff. Do not extend it into unrelated application deployments or
production-data copies.

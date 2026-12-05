# Start here: a headless Shuttle, with no conversation memory

This repository is the operating procedure. Read `README.md`,
`docs/AGENT-START.md`, `docs/HARDWARE.md`, and
`docs/runbooks/00-keyboard-only-bootstrap.md` before requesting physical actions.
Use `docs/runbooks/` in order. Record each phase in the private run directory.

## Start with the keyboard when Ethernet depends on firmware

If the owner says the Shuttle is unreachable until they do the keyboard startup
sequence, make that sequence the first operator step. Use the model and MAC
they already supplied. Open [runbook 00](docs/runbooks/00-keyboard-only-bootstrap.md)
immediately and give the applicable keyboard instructions before general intake,
`./shuttle doctor`, or ISO preparation. Read the required hardware notes first.

The owner needs the USB keyboard and the direct Ethernet cable connected. Watch
the cable passively if it is already identified. The first PXE request can be
observed with no server running. Wait for keyboard completion and Ethernet
evidence before attempting a remote login or installer inspection. If the first
PXE attempt timed out while the server was being prepared, bring up the verified
boot services and use the single restart from runbook 00.

Match keyboard instructions to the actual model and firmware. The recorded
blind arrow-key sequence is for the XH510G2 reference layout and starting state.
For an XH410G, use the model-specific firmware path in runbook 00. If the layout
cannot be confirmed for blind navigation, get a temporary console before saving.

## Scope and defaults

- Provision or recover an x86_64 Shuttle such as an XH410G or XH510G/XH510G2,
  using an Ubuntu workstation, a dedicated Ethernet cable and Ubuntu Server
  24.04 LTS.
- Preserve the workstation's Wi-Fi/default route and every unrelated disk,
  network profile, firewall rule, service and application.
- The normal final account is `shuttle`. Generate a fresh random password for
  each run, enable password SSH for that account, verify it, and give the user
  the **actual IP, username, password, SSH command and generated Relay key** at
  the end.
- After OS installation, follow `docs/runbooks/07-headless-relay.md`. Run the
  linked upstream **headless Debian/Ubuntu installer on the Shuttle as its
  non-root account**. Verify Relay readiness and retain the actual produced key
  privately. This is required; a desktop session/tray panel is not needed.
- On a new installation, set up [Node.js and npm](docs/runbooks/05-first-login-and-handoff.md#install-nodejs-and-npm)
  as the Shuttle's non-root account. Use nvm to install the latest Node.js 24.x
  release at or above `24.14.0` and compatible npm. Pin the installed version
  as the nvm default.
- Before handing off a new installation, install and verify the
  [default tools](docs/runbooks/05-first-login-and-handoff.md#install-default-tools)
  on the Shuttle. Install `@robit/quick-tunnel` under the account's nvm default
  and install Docker Engine (`docker.io`) and `btop` from the Ubuntu archive.
- Do not assume the example MAC, interface names, disk serial, IP, firmware
  revision, device numbering or an old password belongs to this machine.
- The [verification record](docs/VERIFICATION.md) covers physical XH510G2
  and XH410G runs and the checks performed by the package tests.

## First actions

1. If the owner needs the keyboard bootstrap, take the keyboard-first path
   above. Otherwise establish what already boots, current connectivity and
   whether existing data must survive. Recover a reachable existing OS.
2. Read private `./shuttle status` if a run exists. Never regenerate credentials
   over an existing run or repeat an uncertain installation approval.
3. Inspect workstation interfaces, routes, link state and DHCP traffic. Measure
   the target MAC from packets. Correlate it with the physical cable and label.
4. Obtain only missing information. Existing task-specific authorization carries
   forward; do not ask for the same approval repeatedly.
5. Use `./shuttle doctor`, then the documented phase commands. Rendering and
   planning are read-only with respect to host networking and target disks.

## Firmware and hardware rules

- Ethernet lights prove link, not PXE. Caps Lock proves keyboard response, not a
  selected boot menu. DHCP/PXE requests are the observable milestone.
- Intel F-series CPUs lack integrated graphics. Motherboard HDMI/DP cannot
  supply video without a graphics-capable CPU; troubleshoot the actual CPU.
- The tested underside M.2 socket was SATA-only. It is separate from the
  2.5-inch SATA bay. An NVMe module fitting mechanically does not make it NVMe.
- A PCIe-to-NVMe adapter exposed the second drive. Shut down and unplug before
  installation. Disk numbers swapped afterward: select by stripped serial and
  recorded UUID, never `/dev/nvme0n1` or model alone.
- Use runbook 00 for the original successful keyboard-only bootstrap and
  observer dialogue. It is firmware/start-state specific; do not invent a
  universal variant. Stop BIOS keys once PXE appears, correct server-side
  issues, and use the documented single restart if the first attempt timed out.
  If the required firmware state cannot be established, request a console path.

## Destructive boundary

Do not release the installer pause until you have fresh inventory, a unique
short serial, exact udev `ID_SERIAL`, size, firmware mode and signature/mount
checks. Obtain the user's approval for that exact target and erase operation.
If that approval is already explicit in the task, record it and proceed.
`--execute --erase-serial ...` is a technical guard, not a substitute for scope.
Existing-data erasure additionally requires explicit approval and
`--allow-existing-data`. Mounted targets always fail closed.

Never make a failed check green by dropping a serial/MAC/host-key check,
disabling signature verification, or selecting the first/largest disk. A lost
SSH response after approval is an unknown outcome: inspect; do not replay.

## Access, privacy and completion

- In this checkout, private keys, passwords, Relay keys/status, hashes, raw
  inventory, installer seeds and machine reports stay under ignored `.state/`
  (700; secret files 600). On the Shuttle, preserve upstream's private Relay
  identity and the private owner handoff directory in runbook 07. Never commit
  or post these secrets in an issue, PR, screenshot or public CI log.
- Use the per-run installer key only for the paused live environment. Do not
  export the workstation's general SSH key to another machine.
- Pin installer and installed host keys separately. A first-boot regeneration
  is expected history, not permission to silently accept an arbitrary new key.
- Read `docs/runbooks/05-first-login-and-handoff.md`. Test password-only SSH
  with key authentication disabled, verify the expected system disk and
  machine ID, and check SSD boot and system health. Report available storage
  and test write/fsync/read access in the installed account's home directory.
- On a new installation, [enable passwordless sudo](docs/runbooks/05-first-login-and-handoff.md#enable-passwordless-sudo)
  for the verified Shuttle account and confirm `sudo -k -n /usr/bin/id -u`
  returns `0` before handoff.
- Complete the required headless Relay install before the final handoff. Use
  upstream's canonical instructions, check the correct per-user Relay is ready,
  and do not replace its real key with a placeholder or a workstation SSH key.
- Stop the exact PXE services and remove only this run's NAT rules, profile
  and carrier configuration.
  Never reset UFW/iptables or disconnect Wi-Fi as a cleanup shortcut.
- Only after successful verification run `./shuttle credentials`. Finish with
  an actual private user handoff containing those system credentials **and the
  Relay key produced on the Shuttle**, plus the TTY URL. Keep Relay running;
  cleanup applies to the temporary provisioner. If a check fails, state it
  clearly and continue repair. Do not cycle Relay just to recover its key.
- At the end of setup, create and verify the equipment label using the
  [label instructions](docs/runbooks/05-first-login-and-handoff.md#equipment-label).
  Show the owner the private export and ask whether they are satisfied with
  the label or want any changes.
- Keep brief progress updates during work. Report measured facts and remaining
  uncertainty; do not quote a transfer ETA before measuring the current stage.

## Maintaining this package

Run `.venv/bin/python tools/check.py` (see `CONTRIBUTING.md`) before pushing.
Keep `AGENTS.md` canonical; agent-specific entry files only point here.
Do not claim a new physical installation test without actually performing one.
Use focused commits without tool attribution; wait for GitHub CI to pass.

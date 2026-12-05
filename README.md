# Headless Shuttle setup

Install Ubuntu Server on a Shuttle using Ethernet, add the required headless
Relay access, then give its owner the SSH username/password and produced Relay
key. This package preserves the procedures and hardware
lessons from a successful XH510G2 setup, so a new operator or coding agent can
start without conversation history.

The kit supplies private per-run state, authenticated Ubuntu downloads,
UEFI/legacy inspection boot files, isolated-network scripts, a paused installer,
serial-pinned disk approval, first-login verification and a credential handoff.
Post-install setup includes the upstream headless Relay installer,
[Node.js 24.14.0 or newer in the 24.x line, with npm under nvm](docs/runbooks/05-first-login-and-handoff.md#install-nodejs-and-npm),
and the [default tools](docs/runbooks/05-first-login-and-handoff.md#install-default-tools)
`@robit/quick-tunnel`, Docker Engine and `btop`.
Unrelated application deployments are outside its scope.

## Start with an agent

```bash
git clone https://github.com/robit-man/shuttle-headless-setup.git
cd shuttle-headless-setup
codex --yolo "Read AGENTS.md and docs/AGENT-START.md. Help me set up my headless Shuttle."
```

`AGENTS.md` is the repository entry point for Codex. `CLAUDE.md` and the Copilot
instructions route other agents to the same procedure. Clone and agent startup
do not automatically modify your workstation or target.

## What you need

- An Ubuntu Linux provisioning workstation with Internet access, administrative
  access, NetworkManager and a **dedicated wired interface**.
- A direct Ethernet cable to the Shuttle, keyboard access if needed, adequate
  RAM for an installer ISO in memory, and a compatible target SSD.
- UEFI network boot enabled. This PC has no assumed BMC/IPMI. If firmware will
  not start PXE, ordinary Ethernet software cannot change that fact remotely.
- Explicit approval for the selected disk if installing. Recover an existing
  SSH-accessible OS rather than reinstalling it unnecessarily.

See [hardware and firmware](docs/HARDWARE.md), especially **F-series CPU video**
and the **SATA-only underside M.2 socket** on the tested board.

## Only a keyboard and Ethernet?

Start with the [keyboard-only bootstrap](docs/runbooks/00-keyboard-only-bootstrap.md)
if firmware input is needed to make the Shuttle visible on Ethernet. It covers
the XH410G firmware menus and the recorded XH510G2 Delete/arrow/`+`/F4 sequence.
The agent can watch for the first PXE request while the boot server is still
being prepared. Stop firmware key presses when PXE traffic appears.

## Operator quick start

Read the [agent startup procedure](docs/AGENT-START.md) first. These commands are
the phase map, not permission to erase an uninspected disk:

```bash
cp examples/site.json site.json
# Edit the actual interfaces and target MAC. The sample MAC is fictitious.
./shuttle doctor
./shuttle init
./shuttle fetch                         # signed checksums, verified ISO
./shuttle render                        # boot files; no network/disk changes

# Review workstation routing/firewall prerequisites in runbook 02.
# Review these generated scripts before executing either one.
bash .state/network-up.sh --isolated-link-confirmed
./shuttle status
```

Observe the boot server, power on the target once, and wait for the private
inventory report. The installer starts a temporary key-only SSH service and
**waits before storage probing/writes**. Then:

```bash
./shuttle scan --host 192.168.77.2
# Correlate the key with the inventory report and direct-link MAC.
./shuttle trust --kind installer --host 192.168.77.2 --fingerprint SHA256:ACTUAL_FINGERPRINT
./shuttle inspect
./shuttle plan --disk-serial ACTUAL_SHORT_SERIAL
# Obtain target-specific approval, then repeat the exact short serial:
./shuttle install --disk-serial ACTUAL_SHORT_SERIAL --execute --erase-serial ACTUAL_SHORT_SERIAL
```

When the installed SSD boots, its host key may differ from the live installer.
Pin its observed key separately, verify the new account, and print the handoff:

```bash
./shuttle scan --host 192.168.77.2
./shuttle trust --kind installed --host 192.168.77.2 --fingerprint SHA256:ACTUAL_INSTALLED_FINGERPRINT
./shuttle verify --host 192.168.77.2
# Required: follow runbook 07 on the installed Shuttle and retain its Relay key.
./shuttle credentials
```

The final command displays the **actual host, username, fresh password, SSH
command, machine ID and host fingerprint**, only after system verification succeeds.
The agent must also complete the [required headless Relay install](docs/runbooks/07-headless-relay.md)
and include its **actual generated Relay key** and TTY URL in the same owner
handoff. The system-credential command does not install or verify Relay itself.
Passwords are generated locally for each run; this repository contains none.
Use runbook 05 to move to the normal LAN, verify its new DHCP address, stop PXE
and deliver the final LAN credentials to the owner.

All commands accept global `--config PATH --state PATH` **before** the phase
name. Keep `site.json` and `.state/` private and ignored. They make interruption
recovery possible without relying on agent memory.

## Procedures

| Procedure | Purpose |
| --- | --- |
| [Agent start](docs/AGENT-START.md) | Intake, phase/resume map, acceptance checklist |
| [Hardware](docs/HARDWARE.md) | Video, slots, firmware, PCIe and boot evidence |
| [00 — Keyboard-only bootstrap](docs/runbooks/00-keyboard-only-bootstrap.md) | Exact recovered key presses, observer dialogue, PXE-to-agent-SSH transition |
| [01 — Discovery](docs/runbooks/01-discovery.md) | Determine what already boots; measure the MAC |
| [02 — Provisioner](docs/runbooks/02-provisioner.md) | Downloads, signed boot chain, isolated network |
| [03 — Boot and inspect](docs/runbooks/03-boot-and-inspect.md) | Capture milestones and pin live SSH |
| [04 — Install](docs/runbooks/04-install.md) | Approved serial, exact udev ID, paused autoinstall |
| [05 — Login and handoff](docs/runbooks/05-first-login-and-handoff.md) | Password SSH, LAN migration, cleanup, default tooling, handoff |
| [06 — Second SSD](docs/runbooks/06-secondary-nvme.md) | Adapter installation, blank-disk guards, UUID mounts |
| [07 — Required headless Relay](docs/runbooks/07-headless-relay.md) | Upstream Debian/Ubuntu headless install, ready Relay and key handoff |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Symptom → observation → bounded next action |
| [Historical success](docs/evidence/HISTORICAL-SUCCESS.md) | What was actually verified on the original hardware |
| [Verification](docs/VERIFICATION.md) | Packaged-tool tests and limits of available evidence |

## Defaults and boundaries

The installer inventories the available disks before you approve one. The
approved disk uses UEFI/GPT with 1 GiB for EFI and the remaining space for the
ext4 root filesystem. The Ubuntu installer sizes any swap file. A legacy
iPXE path can reach inspection, but disk installation refuses non-UEFI boot.

Full DHCP authority runs only on an isolated cable. Never start the generated
DHCP service on the normal router/switch LAN. No broad firewall reset, default
route replacement, firmware update, or automatic formatting of a second disk is
part of the default procedure.

The original XH510G2 setup succeeded in October 2026. A later XH410G run
verified UEFI PXE, SSD installation, password SSH, and Relay after reboot and
a LAN move. [Verification](docs/VERIFICATION.md) records the manual fixes used
during that run and the automated checks for the later script changes.

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Sources](docs/SOURCES.md)

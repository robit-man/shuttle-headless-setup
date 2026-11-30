# 00 — Keyboard-only bootstrap: from a blank screen to agent SSH

This is the missing hands-on bridge: the owner has a USB keyboard and Ethernet,
the motherboard video outputs do not work, and the agent cannot yet see a live
OS. It records the **actual successful sequence recovered from the original
October 16 conversation**, followed by the network and SSH checkpoints.

The reference machine was an XH510G2 with the shared XH510G board, BIOS 1.05 and
an i3-10105F. The sequence was derived from the published XH510G2 BIOS layout
(the original instructions cited printed manual pages 6 and 13). It assumes the
same menu arrangement and **LAN Boot ROM currently disabled**. It is a
firmware-specific recovery procedure, not a universal sequence for every PC.

## 1. The agent prepares first

Before asking the owner to touch the keyboard:

1. Read `../HARDWARE.md` and runbooks 01–02. Confirm the CPU/video situation,
   physical link, isolated topology and the scope of any firmware changes.
2. Have the verified boot assets, DHCP/TFTP and HTTP services ready. Preserve
   the workstation's Wi-Fi Internet route.
3. Start a bounded capture of **all** DHCP traffic on the dedicated cable; do
   not filter solely on a MAC that may have been transcribed incorrectly.
4. Explain that this attempt changes a persistent firmware setting and saves
   it. Proceed only when the owner has authorized that change for this box.
5. Confirm no running OS/installer is performing disk writes before a forced
   power-off. Prefer an already powered-off box or graceful shutdown when one
   is available.

An example observer command (replace the interface):

```bash
sudo timeout 180 tcpdump -ni ACTUAL_PXE_NIC -c 200 -e \
  'arp or udp port 67 or udp port 68 or udp port 69 or tcp port 8089'
```

Use the private service logs alongside the capture. The agent should be ready
to read the result as soon as the owner's action finishes.

## 2. Exact keyboard sequence that worked

The original instructions, delivered at **2026-10-16 08:49:31 UTC**:

1. Leave the **USB keyboard and direct Ethernet cable connected**.
2. Start with the Shuttle off. In the original unknown boot state, the owner
   was told to hold Power until it turned off, release, **wait five seconds**,
   then press Power once. Do not hard-power-off an active installation to
   recreate this starting state.
3. Immediately tap **Delete repeatedly for 20 seconds**, then stop.
4. Press **Right Arrow once**.
5. Press **Down Arrow four times**, then **Enter**. **Wait two seconds**.
6. Press **Down Arrow twice**, then **`+` once**. Use the **numpad `+`** or
   **Shift + `=`**. This was the attempted LAN Boot ROM enable action.
7. Press **F4**, then **Enter** to save and restart.
8. **Leave it alone for 90 seconds** while the agent watches the network.

Compact operator cue, after reviewing the assumptions:

```text
Off → wait 5 s → Power on
Delete repeatedly 20 s → stop
Right ×1
Down ×4 → Enter → wait 2 s
Down ×2 → + ×1
F4 → Enter
Wait 90 s; no more keys
```

The owner confirmed success at **08:51:15 UTC**. By **08:51:31 UTC**, the agent
observed **UEFI PXE requests**. The observation established that firmware had
entered network boot; the unseen selected menu item was not independently
photographed. The enabling action and subsequent packets are the recorded
success, rather than an assertion about every BIOS revision's layout.

If the start state/layout cannot be justified, do not blindly save arbitrary
firmware changes. Use the appropriate console path or obtain a verified layout.
If no packets appear, investigate before repeating the sequence: another `+`
could change the setting again or affect a different field.

## 3. Stop BIOS key presses as soon as PXE appears

The first requests revealed that the actual MAC differed from the initially
supplied one. The agent corrected the known-client DHCP policy, then adjusted
the reply for UEFI. A lease and boot-loader request were observed at
**08:52:54 UTC**.

For this package, verify:

- The on-wire MAC matches the configured target and inspection seed.
- Client architectures 7/9 receive signed UEFI shim and the correct next-server
  address; legacy firmware/iPXE get their separate paths.
- TFTP can fetch the adjacent signed GRUB and its configuration.
- The direct-link setup uses ordinary known-client DHCP; it does not require
  introducing an unplanned ProxyDHCP/vendor negotiation on UDP 4011.

If the MAC is wrong, correct it before another boot. This package treats a
MAC change as a new run identity: stop the old run's owned services, correct
`site.json`, initialize a separate private state directory, reuse/reverify the
cached ISO, render, and start the corrected run. Do not edit the old run digest
to bypass its identity guard. No disk has been approved at this stage.

The first firmware attempt had timed out while the server was being corrected.
Once the server was ready, the agent requested exactly:

> Press **Ctrl + Alt + Delete once**, then leave it alone—**no BIOS keys**.

The owner confirmed that restart at **08:54:33 UTC**. By **08:55:05 UTC**, the
signed boot loader had downloaded and Ubuntu's kernel/installer were loading.
Do not repeat the Delete/arrow/F4 sequence when only a normal PXE retry is
needed.

## 4. Wait for the agent-visible live environment

The original image download was observed at 58% at **08:57:19 UTC** and 90% at
**08:58:19 UTC**. No additional keyboard input was requested. These timestamps
describe that run, not a promised download duration for another network.

The remaining milestones are:

1. HTTP downloads the ISO and the correct NoCloud seed.
2. The early command validates the MAC and starts temporary key-only root SSH.
3. Inventory arrives and the installer remains **paused before disk writes**.
4. The agent checks the physical-link MAC and reported SSH fingerprint, pins
   the live identity, and successfully requests fresh inventory over SSH.

With the default private run and isolated address:

```bash
cat .state/reports/installer.json
./shuttle scan --host 192.168.77.2
./shuttle trust --kind installer --host 192.168.77.2 \
  --fingerprint SHA256:ACTUAL_REPORTED_AND_VERIFIED_FINGERPRINT
./shuttle inspect
```

For a separate state directory, put global `--config ... --state ...` before
each command, and use that run's files. See runbook 03 for the physical bootstrap
trust boundary and host-key checks.

**Successful transition:** pinned live SSH returns current hardware/disk
inventory and the installer is still waiting for approval. At that point the
agent can inspect, prepare the approved serial-specific configuration and
complete setup through runbooks 04–05. The temporary live login is not the
owner's final account: the agent must later verify and deliver the installed
system's username/password and LAN address.

## Earlier attempts that did not solve this box

These are recorded failure history, not a sequence to mechanically repeat:

| Attempt | Observed result |
| --- | --- |
| F7 repeatedly 15 s → stop → wait 2 s → Enter once | No incoming PXE traffic |
| F7 repeatedly 15 s → Down once → Enter | No incoming PXE traffic |
| F11 repeatedly 15 s → Enter; Fn+F11 if the keyboard used media functions | No incoming PXE traffic |
| F7 repeatedly 15 s → Down twice → Enter | No incoming PXE traffic |
| Caps Lock twice | Indicator toggled; keyboard response only |
| Solid Ethernet lights | Physical link only |

The successful change was the later Delete/Advanced-menu/LAN-ROM/save sequence.
The agent's packet observation, server corrections and single Ctrl+Alt+Delete
retry were also necessary to reach the controllable installer.

## Source and evidence boundary

This runbook was reconstructed from the original agent/operator messages for
08:49–08:58 UTC on October 16, plus the dated installation notes. Raw conversation
logs, personal paths, machine identifiers and credentials are not published.
The newly recovered instructions have not been physically re-tested on the
relocated box. [Shuttle manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH510G2/Manual/USER_MANUAL.PDF)

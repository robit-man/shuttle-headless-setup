# 00 — Keyboard-only bootstrap: from a blank screen to agent SSH

## 1. Start with the owner at the keyboard

If the owner needs to put the Shuttle into network boot before it is reachable,
give them the model-specific keyboard instructions first. Use the model and
label MAC they already provided. Complete the first keyboard attempt before
expecting SSH or live inventory. The full intake, `./shuttle doctor`, ISO
download and boot server can follow this first attempt.

1. Read [the hardware notes](../HARDWARE.md). Have the owner keep the USB
   keyboard and direct Ethernet cable connected. Start from powered off or
   have the owner shut down gracefully if an OS is running.
2. If the dedicated Ethernet interface is known, start the passive capture
   below before power-on. Watch all DHCP traffic on that cable so a mistyped
   label MAC cannot hide the request. This capture works without a DHCP server.
3. Give the applicable keyboard sequence. Explain that saving the LAN boot
   settings changes firmware configuration and get the owner's authorization
   for that change. Use the XH410G steps below or the recorded XH510G2 sequence
   in section 2 when its firmware and starting state match.
4. Stop firmware navigation once PXE packets appear. Identify the source MAC
   and client architecture. If boot services were still being prepared, finish
   runbooks 01–02, then use the single normal restart in section 3 after the
   first PXE attempt has timed out.

An example observer command (replace the interface):

```bash
sudo timeout 180 tcpdump -p -l -n -i ACTUAL_PXE_NIC -c 200 -e -vv \
  'arp or (udp and (port 67 or port 68 or port 69)) or tcp port 8089'
```

Use private service logs alongside the capture once services are running. If
the first attempt is silent, verify the cable path, link and capture interface.
If firmware state remains uncertain, use a temporary console before saving any
changes.

### XH410G keyboard sequence

Shuttle's manual shows Main as the initial Setup tab, TPM Configuration as the
first Advanced item, and High Definition Audio as the first item in OnBoard
Device Configuration. In that layout, LAN Boot ROM is five Down presses from
High Definition Audio. The sequence below uses the menu order and starting
selections shown on printed pages 6 and 12. Use the blind sequence only after
confirming the actual firmware has that layout, LAN Function is enabled, and
LAN Boot ROM is disabled. The menu steps come from the manual screenshots. The
20-second Delete timing comes from the recorded XH510G2 boot in section 2.
[Shuttle XH410G manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH410G/Manual/USER_MANUAL.PDF)

```text
Power on → immediately tap Delete repeatedly for 20 seconds → stop
Right ×1 → Advanced
Down ×4 → Enter → OnBoard Device Configuration
Down ×5 → Onboard LAN Boot ROM
+ ×1 → Enabled
F4 → Enter → save and restart
Wait for the agent to check for a DHCP/PXE request
```

If the firmware layout or starting settings are unknown, use a temporary
display through the installed CPU's graphics or a suitable discrete GPU and
follow the named menus:

1. Power on and tap **Delete** to enter Setup.
2. Open **Advanced → OnBoard Device Configuration**. Check that **OnBoard LAN
   Function** and **Onboard LAN Boot ROM** are both **Enabled**.
3. Press **F4**, then **Enter** to save any changes and restart. Choose the
   visible **UEFI IPv4/PXE** entry in the one-time boot menu if available. To
   use **Boot → Boot Device Priority** instead, set the visible UEFI network
   entry first and save with **F4**. If the entry appears only after enabling
   LAN Boot ROM and restarting, return to Setup to select it.
4. Leave the keyboard alone after starting the network boot while the agent
   checks for DHCP/PXE.

On the verified XH410G, the direct link showed carrier and received zero frames
after a blind attempt. A temporary PCIe graphics card exposed the disabled LAN
Boot ROM setting. Enabling it at the console produced UEFI PXE traffic. Move
to a console once a healthy direct connection and a measured startup show no
PXE request. Another blind `+` can reverse the selected setting.

## 2. Recorded XH510G2 keyboard sequence

The reference machine was an XH510G2 with the shared XH510G board, BIOS 1.05 and
an i3-10105F. The sequence assumes the reference menu arrangement and **LAN Boot
ROM currently disabled**. The original instructions cited printed pages 6 and
13 of the XH510G2 manual.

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

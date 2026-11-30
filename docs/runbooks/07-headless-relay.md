# 07 — Required post-install headless Relay access

Install [Cloudflared Quick Tunnel Tray](https://github.com/robit-man/cloudflared-quick-tunnel-tray)
as part of every new Shuttle setup. Use its
[Headless install on Debian or Ubuntu](https://github.com/robit-man/cloudflared-quick-tunnel-tray#headless-install-on-debian-or-ubuntu)
instructions. This step is required before the final credential handoff.

## Where and when to run it

Run the upstream headless installer **on the installed Shuttle**, signed in as
the ordinary account that will own Relay, normally `shuttle`. Do not run it on
the provisioning workstation, inside the live PXE installer, or as a root-owned
Relay session. The command itself uses sudo for package/service installation.

Do this after the installed account's password-only SSH works and the Shuttle
has Internet access. It may use the provisioner's direct-link forwarding or the
regular LAN. The headless path does not need a desktop, monitor or tray panel;
do not install a desktop just to display the tray.

When running it through SSH, use an interactive terminal for the upstream
installer's sudo password prompts. For example, from this checkout:

```bash
ssh -t -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile=.state/private/installed_known_hosts USER@ACTUAL_LAN_IP
```

## Install using the upstream headless procedure

1. Read the current upstream **headless** section at the link above. Use its
   published one-liner, including its package checksum verification. This
   runbook links the canonical installer rather than maintaining a second copy
   that could drift.
2. Run that one-liner in the non-root Shuttle account's session. It installs
   the matching Debian package and OpenSSH, enables the broker/update services,
   starts Relay, and returns the generated **Relay key**.
3. Treat that output as a secret. Capture it privately for the owner; do not
   place it in a public issue, commit, screenshot or build log.
4. If the command fails or Relay is not ready, repair it before claiming that
   post-install setup is complete. A successful base OS installation alone
   does not complete this requirement.

Do not mix an existing source (`setup.sh`) installation with the Debian package
without following upstream's migration instructions. Preserve existing Relay
identity/state. On a fresh setup, use the headless package path above.

## Verify and retain the actual key

After installation, these commands run **as the Shuttle user**, without sudo:

```bash
set -eu
umask 077
relay_handoff_dir="${XDG_STATE_HOME:-$HOME/.local/state}/shuttle-setup"
install -d -m 700 "$relay_handoff_dir"
cloudflared-quick-tunnelctl start --relay --json > "$relay_handoff_dir/relay-status.json"
python3 - "$relay_handoff_dir/relay-status.json" "$relay_handoff_dir/relay-key" <<'PY'
import json, os, pathlib, pwd, re, sys
status = json.loads(pathlib.Path(sys.argv[1]).read_text())
owner = pwd.getpwuid(os.getuid()).pw_name
key = status.get("relay_key", "")
if not (os.getuid() != 0 and status.get("state") == "ready"
        and status.get("mode") == "relay-tty"
        and status.get("owner_user") == owner
        and status.get("owner_uid") == os.getuid()
        and status.get("port") == 22
        and isinstance(key, str) and re.fullmatch(r"[0-9a-f]{64}", key)):
    sys.exit("Relay is not ready for the expected non-root SSH account")
target = pathlib.Path(sys.argv[2])
target.write_text(key + "\n")
target.chmod(0o600)
print("Relay ready; its key was retained privately for the final handoff.")
PY
systemctl is-active ssh.service cloudflared-quick-tunnel.service cloudflared-quick-tunnel-auto-update.timer
```

The second `start` reuses the existing Relay identity. **Do not use `cycle` to
retrieve the first-run key**: cycling deliberately rotates it and invalidates
the previous handoff. The raw status file also contains secret connection
material; keep it private alongside the key.

Check the returned `relay_settings` and upstream's startup/update behavior.
Fresh headless installs enable the update timer and default Relay startup/
restart preferences. Respect an existing owner's deliberate settings when
recovering a reused OS. A graphical indicator being absent on this headless
machine is not a failure of the system broker or per-user Relay.

Where a client is available, open [TTY](https://tty.pointblankllc.com/), paste the
actual Relay key, and verify login with the installed SSH username/password.
Record whether that end-to-end client check was performed. Do not equate a
local service status check with an independently tested browser connection.

## Keep access through network moves and cleanup

Upstream's Relay uses outbound HTTPS WebSocket on TCP 443. It does not require
opening inbound router ports or retaining the workstation's PXE server. With
the same Unix account and private Relay state, the key survives network moves
and reboots. After moving the Shuttle to its final LAN, recheck the service and
per-user Relay status. Do not generate a replacement identity unnecessarily.

Stop only the workstation's provisioning services/rules during setup cleanup.
Leave the Shuttle's SSH service, broker and Relay running for the owner. Never
delete its private Relay identity as if it were a disposable installer key.

## Final owner handoff

Return to runbook 05. Combine the freshly verified system credentials from
`./shuttle credentials` with the **actual key produced on the Shuttle**:

```text
SSH: ssh <actual-username>@<actual-LAN-IP>
Username: <actual-username>
Password: <fresh generated password from this run>
TTY: https://tty.pointblankllc.com/
Relay key: <actual 64-character key produced by the headless install>
```

The Relay key is not an SSH private key or a substitute for the system password.
The owner pastes it into TTY, then signs in using the same SSH account. Share
the complete handoff privately, including on the first successful setup run.

This is a new post-install requirement, based on the upstream headless procedure
reviewed for this package. It is not a claim that Relay was installed during
the historical October hardware run or tested on the now-relocated Shuttle.

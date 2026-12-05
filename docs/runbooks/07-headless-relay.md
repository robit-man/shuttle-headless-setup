# 07 — Required post-install headless Relay access

Install [Quick Tunnel](https://github.com/robit-man/quick-tunnel)
as part of every new Shuttle setup. Use its
[Headless install on Debian or Ubuntu](https://github.com/robit-man/quick-tunnel#headless-install-on-debian-or-ubuntu)
instructions. This step is required before the final credential handoff.
Install the npm CLI separately with the [default tools](05-first-login-and-handoff.md#install-default-tools)
after pinning Node.js.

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

### Recover an optional tray restart failure

On Ubuntu 24.04, the tested package version 2.8.1 reached its `postinst` and
failed with `Failed to try-restart cloudflared-quick-tunnel-indicator.service`
and `Unit ... not found`. Ubuntu's `deb-systemd-invoke` sent the tray restart
to the system manager, while the tray is a user unit. The system broker had
already started. Check that the failing unit and action match before using
this recovery. Leave any existing `/usr/sbin/policy-rc.d` in place and inspect
it with its owner before attempting a policy change.

On the Shuttle, configure the unpacked package with a temporary rule that
skips only the optional tray restart:

```bash
sudo sh <<'SH'
set -eu
policy=/usr/sbin/policy-rc.d
test ! -e "$policy" && test ! -L "$policy" || exit 1
temporary=$(mktemp /usr/sbin/.shuttle-relay-policy.XXXXXX)
cleanup() {
    if [ "$policy" -ef "$temporary" ]; then unlink "$policy"; fi
    unlink "$temporary"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
cat > "$temporary" <<'POLICY'
#!/bin/sh
if [ "${1:-}" = cloudflared-quick-tunnel-indicator.service ] && [ "${2:-}" = try-restart ]; then
    exit 101
fi
exit 0
POLICY
chmod 0755 "$temporary"
ln "$temporary" "$policy"
dpkg --configure cloudflared-quick-tunnel-tray
SH
```

Check `dpkg-query -W cloudflared-quick-tunnel-tray` and `dpkg --audit`. Confirm
the temporary policy was removed. Run the canonical headless installer again
as its non-root owner to enable the update timer and obtain the actual Relay key.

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

Check the returned `relay_settings.start_at_boot` and `restart_after_update`
settings and use `systemctl is-enabled` to verify that SSH, the broker and the
update timer will start on future boots. Respect an existing owner's deliberate
settings when recovering a reused OS.

Where a client is available, open [TTY](https://tty.pointblankllc.com/), paste the
actual Relay key, and verify login with the installed SSH username/password.
Compare the browser's presented SSH fingerprint with the installed pin when
shown. Record whether the end-to-end client check was performed.

## Keep access through network moves and cleanup

Upstream's Relay uses outbound HTTPS WebSocket on TCP 443. It does not require
opening inbound router ports or retaining the workstation's PXE server. With
the same Ubuntu installation, Unix account and private Relay state, the key
survives network moves and reboots. After moving the Shuttle to its final LAN,
compare the ready Relay key with the retained key and verify password SSH at
the router-assigned address. Run the browser login check after the move when
possible.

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

The [verification record](../VERIFICATION.md) describes the physical XH410G
Relay installation, reboot, LAN move, and browser login.

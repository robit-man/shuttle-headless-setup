# 05 — Verify SSD boot, migrate to LAN, and give access to the owner

## Pin the installed system separately

The original install regenerated its SSH host key at first boot despite an
attempt to copy the live key. Expect a **new installed identity**, verify it,
and pin it separately from the live installer:

```bash
./shuttle scan --host 192.168.77.2
./shuttle trust --kind installed --host 192.168.77.2 \
  --fingerprint SHA256:ACTUAL_INSTALLED_FINGERPRINT
./shuttle verify --host 192.168.77.2
```

Correlate with the same direct physical cable and observed MAC. A host-key
change on an untrusted network is not explained merely by an installation plan.
Never disable strict host checking or replace the pin silently.

Verification uses the generated password with **public-key authentication
disabled** and runs the privileged checks with sudo. It checks the expected MAC,
system-disk serial behind `/`, UEFI/ext4 disk boot, machine ID, ownership of the
home directory, a write/fsync/read as the account, effective password SSH and
failed systemd units. It records root filesystem capacity and the available space
at `/` and the account's home in private `reports/verification.json`.

Also inspect the actual boot entry and storage/network details:

```bash
# Log in using the new account and password:
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password USER@DIRECT_IP
sudo efibootmgr -v
findmnt /
findmnt /boot/efi
lsblk -f
df -h / "$HOME"
ip -br -4 address
ip -4 route
sudo systemctl --failed
```

Ubuntu's SSD entry should be the intended boot/current entry. Do not copy the
historical `0000`/boot-order values to another firmware. If modifying priority
is necessary, inspect the exact current EFI entries first.

## Install headless Relay access — required

Complete [runbook 07](07-headless-relay.md) using the upstream
[headless Debian/Ubuntu installer](https://github.com/robit-man/quick-tunnel#headless-install-on-debian-or-ubuntu).
Run it on the **installed Shuttle as its non-root account**, not on the
workstation or live installer. It needs Internet access, not a desktop session.
Verify the correct per-user Relay is ready and retain its actual generated key
privately for the same final handoff as the system username/password.

This may be completed on the direct link with forwarding or after the LAN move.
In either case, it is required before declaring setup finished. The instructions
and final template below apply even on the first setup run.

## Move to the regular LAN

1. Shut down gracefully (`sudo systemctl poweroff`) and wait for power-off.
2. Move the Shuttle cable to the owner's router/switch, keeping the workstation
   on Wi-Fi. Power on the Shuttle.
3. Find its DHCP lease by the **observed MAC**. The old isolated IP no longer
   identifies it. Router leases are preferred; `ip neigh` is supplementary and
   may omit a client the workstation has not contacted.
4. Scan the measured LAN IP. Its installed fingerprint must match the pin from
   the direct link; add that address to this run's installed known-host file.
5. Verify password SSH, machine ID and storage again at the LAN address:

```bash
./shuttle scan --host ACTUAL_LAN_IP
./shuttle trust --kind installed --host ACTUAL_LAN_IP \
  --fingerprint SHA256:SAME_INSTALLED_FINGERPRINT
./shuttle verify --host ACTUAL_LAN_IP
```

The reference topology had a Wi-Fi workstation and a wired switch-connected
Shuttle; that is normal. Do not try to put the workstation's Internet back on
the now-unused direct Ethernet cable. A router DHCP reservation can stabilize
the address with the owner's authorization. Cross-site access needs an existing
VPN/approved remote-access path; the required Relay supplies a separate TTY
access path. A private LAN IP itself is not globally routable. Recheck Relay
after the network move; preserve its existing key and identity.

## Stop exactly this run's provisioning resources

```bash
bash .state/network-down.sh
ip -4 route get 1.1.1.1
```

The script stops only its named DHCP/HTTP units, removes the three exact
commented rules, and deletes its temporary NetworkManager profile and carrier
configuration. It does not flush firewalls, delete other profiles, reset routing,
or restart unrelated containers. If startup failed halfway, the same marker and
exact cleanup apply.
Leave the **Shuttle's** SSH service, Relay broker and generated Relay identity
intact. They are the owner's ongoing access, not temporary PXE resources.

Review any firewall exceptions you added manually and remove exactly those.
If IPv4 forwarding was changed from 0, restore that prior value only after
checking no other routing/VPN/container user now needs it. The bounded journal
namespace configuration remains installed; it is not an active boot service.

Confirm a normal SSD boot with the PXE server stopped. The installed account
must still be reachable. Re-run verification if a final reboot or address change
occurred; a password/login result from another address is not final evidence.

## Enable passwordless sudo

On a new installation, enable passwordless sudo for the verified Shuttle
account after password SSH and the privileged checks pass. On a recovered
installation, apply it when the owner requests it. Use a dedicated sudoers
drop-in for the named account. [sudoers reference](https://manpages.debian.org/trixie/sudo/sudoers.5.en.html)

Open the drop-in from your authenticated SSH session.

```bash
sudo visudo -f /etc/sudoers.d/99-shuttle-nopasswd
```

Add this line, substituting the verified username if it differs from `shuttle`.

```sudoers
shuttle ALL=(ALL:ALL) NOPASSWD: ALL
```

Save the file, validate the full policy, and test as the Shuttle account.

```bash
sudo visudo -c && sudo -k -n /usr/bin/id -u
```

The last command must print `0` without a password prompt. The `-k -n` options
test the rule without relying on a cached sudo login. If the test fails, inspect
the account's matching rules with `sudo -l` before handoff. [sudo reference](https://manpages.debian.org/trixie/sudo/sudo.8.en.html)

## Install Node.js and npm

Run this on the installed Shuttle in a Bash SSH session as the non-root
account (normally `shuttle`). It bootstraps nvm `v0.41.0` when needed, resolves
the newest Node.js 24.x release, and checks that it is at least `24.14.0` before
installing it with the latest compatible npm. The default alias pins the exact
installed Node.js release. Rerun the block to move the pin to a newer 24.x release.
[nvm release](https://github.com/nvm-sh/nvm/releases/tag/v0.41.0) · [nvm usage](https://github.com/nvm-sh/nvm/blob/v0.41.0/README.md)

```bash
(
  set -e
  export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
  if [[ ! -s "$NVM_DIR/nvm.sh" ]]; then
    mkdir -p "$NVM_DIR"
    nvm_installer=$(mktemp)
    trap 'unlink -- "$nvm_installer"' EXIT
    curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.41.0/install.sh \
      -o "$nvm_installer"
    PROFILE="$HOME/.bashrc" bash "$nvm_installer"
  fi
  . "$NVM_DIR/nvm.sh"

  node_release=$(nvm version-remote 24)
  if [[ ! "$node_release" =~ ^v24\.([0-9]+)\.[0-9]+$ ]] ||
    (( BASH_REMATCH[1] < 14 )); then
    printf 'Expected Node.js 24.x at or above 24.14.0, got %s\n' "$node_release" >&2
    exit 1
  fi
  nvm install --latest-npm "$node_release"
  nvm alias default "$node_release"
  node --version
  npm --version
)
```

Open a fresh SSH session to confirm the account loads nvm automatically.

```bash
nvm --version
nvm version default
node --version
npm --version
command -v node
command -v npm
```

The default and active Node.js versions should match and be `v24.14.0` or
newer within `v24.x`.
Both binaries should resolve under `$NVM_DIR/versions/node/`. Record the
versions in the private run notes. For non-interactive commands, source
`$NVM_DIR/nvm.sh` explicitly and run `nvm use default` before invoking Node.js or npm.

## Install default tools

On a new installation, run these commands on the installed Shuttle before the
owner handoff. From the Shuttle user's SSH session, select the pinned Node.js
version and install the Quick Tunnel npm CLI into that nvm version. The npm CLI
is available alongside the system Relay service installed in runbook 07.
[npm package](https://www.npmjs.com/package/@robit/quick-tunnel) · [Quick Tunnel npm instructions](https://github.com/robit-man/quick-tunnel#install-with-npm)

```bash
nvm use default &&
  npm install --global @robit/quick-tunnel &&
  npm list --global --depth=0 @robit/quick-tunnel &&
  quick-tunnel --version
```

Install Docker Engine and `btop` from the Ubuntu package archive. Use `sudo`
for Docker commands and check the daemon as well as the CLI.
[Docker version reference](https://docs.docker.com/reference/cli/docker/version/)

```bash
sudo apt-get update &&
  sudo apt-get install -y docker.io btop &&
  sudo systemctl enable --now docker.service &&
  systemctl is-enabled docker.service &&
  sudo docker version --format '{{.Server.Version}}' &&
  btop --version
```

Record the three tool versions in the private run notes. When moving the nvm
pin to a newer Node.js version, run the npm block again under that version.

## Final handoff — required

```bash
./shuttle credentials
```

This command refuses unverified or stale runs. Give its actual values privately
to the user, adding the actual Relay key saved in runbook 07, in this format:

```text
Password login is enabled and tested.
SSH: ssh <actual-username>@<actual-LAN-IP>
Username: <actual-username>
Password: <fresh generated password from this run>
Host fingerprint: <verified installed fingerprint>
TTY: https://tty.pointblankllc.com/
Relay key: <actual 64-character key produced on the Shuttle>
```

Do not give only a workstation key path, a placeholder password, or an offer to
enable password login later. Another machine must be able to use the account's
password. Never put the resulting handoff in GitHub, public logs or screenshots.
`./shuttle credentials` prints the system-login portion; the agent must append
the independently produced Relay key. The command does not itself install or
verify Relay, and its output alone is not the full setup-completion gate.

After the owner has retained the password, retire only this run's temporary
installer key and served seed, with PXE stopped. Preserve required private
verification/identity records for future recovery. A later agent can start from
those records and the owner's credentials; no conversation memory is required.

## Equipment label

After LAN SSH and Relay verification, open the local [label generator](../index.html)
and fill it from this Shuttle's private run state and the owner's choices.
Use choices already given during setup and leave unspecified optional fields blank.

| Generator field | What to enter |
| --- | --- |
| Company / org and Header info | The owner's organization and site or department. |
| System title | The owner-assigned equipment name, such as `SHUTTLE-03`. Use the verified hostname if the owner gave no separate name. |
| Node / hostname and Node version | The verified OS hostname and the owner-supplied version, if any. |
| QR identifier | The exact 64-character Relay key produced on this Shuttle. Enter the key by itself. |
| Username and Password | The verified SSH account. Enable **Print password in clear text** when the owner wants it visible. Otherwise clear the checkbox or leave the password blank. |
| MAC address and IP address | The observed Ethernet MAC. Leave IP blank for DHCP, including a reservation tied to one router. Include an address only if it is configured to be stable across the intended networks. |
| System specifications | Use the measured CPU, graphics, memory, installed storage and OS. Fill the asset and role fields from the owner's designation or the verified inventory. Leave unknown fields blank. |

Use white on black and export a 4 × 6 inch, 300 DPI PNG unless the owner
requests another format. Use **Print 4 × 6** to save a PDF if needed. Check the
preview for the intended title, hostname, site and password visibility. Scan
the exported QR locally and compare its payload with the retained Relay key.

Save the exports in `private/labels/` under the run's ignored state directory
with mode `600`, using filenames based on the equipment name. Keep the actual
credentials out of the reusable HTML and repository. Deliver the label in the
private handoff or via an owner-approved destination for its contents. A
password-visible copy contains both the login password and Relay access key.

Show the finished label to the owner at the end of setup and ask, “Are you
satisfied with the label, or would you like any changes?” Regenerate and verify
the export if the owner requests a revision.

## Existing OS: enable password login without reinstalling

If a trusted SSH/key/console login already exists, preserve the OS and disks.
Verify machine identity and the intended account first. With the owner's
authorization, generate a new random password (`secrets.token_urlsafe(18)` is
the kit's mechanism) and set it using `chpasswd` through stdin, or `sudo passwd
USER` interactively. Do not pass a password on a process command line.

Back up `/etc/ssh/sshd_config`. Append a user-specific block **at the end** of
the main file, after global directives and Includes:

```text
Match User ACTUAL_USER
    PasswordAuthentication yes
```

Inspect existing Match blocks first; avoid conflicting duplicates. Do not place
a Match block in an early Include that would accidentally put later global
directives inside a Match context. `Match all` is not a general escape back to
every global-only setting.

```bash
sudo sshd -t
sudo sshd -T -C user=ACTUAL_USER,host=ACTUAL_HOST,addr=CLIENT_IP
sudo systemctl reload ssh.service
```

Effective `passwordauthentication` must be `yes` and `authenticationmethods`
must permit password-only authentication. Keep the working trusted session
open until a **separate** password-only SSH login succeeds. Restore the exact
configuration backup if validation/reload fails. Then hand the new password to
the owner privately. Do not change root login or unrelated users as a shortcut.

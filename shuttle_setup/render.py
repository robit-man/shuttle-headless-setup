"""Generate reviewable boot files; rendering never changes a network or disk."""

import hashlib
import json
from pathlib import Path
import pwd
import shlex
import sys

from .core import EFI_SIZE_GIB, write_private


def cloud_config(data):
    # JSON is a YAML flow mapping, accepted by cloud-init/Subiquity. No YAML
    # serializer or ad-hoc string substitution is involved in disk identifiers.
    return "#cloud-config\n" + json.dumps({"autoinstall": data}, indent=2) + "\n"


def base_install(config, password_hash):
    username = config["username"]
    # Keep global password authentication off; explicitly allow the new account
    # at the end of sshd_config after Ubuntu's global Include directives.
    ssh_command = (
        "printf '\\n# Shuttle operator account\\nMatch User " + username + "\\n    PasswordAuthentication yes\\n' >> /etc/ssh/sshd_config; "
        "install -d -m 0755 /run/sshd; /usr/sbin/sshd -t"
    )
    return {
        "version": 1,
        "refresh-installer": {"update": False},
        "locale": "en_US.UTF-8",
        "keyboard": {"layout": "us"},
        "timezone": config["timezone"],
        "source": {"id": "ubuntu-server-minimal", "search_drivers": False},
        "identity": {"hostname": config["hostname"], "username": username, "password": password_hash},
        "ssh": {"install-server": True, "allow-pw": False, "authorized-keys": []},
        "network": {"version": 2, "ethernets": {"shuttle": {"match": {"macaddress": config["target_mac"]}, "dhcp4": True, "dhcp6": False}}},
        "late-commands": [
            ["curtin", "in-target", "--target=/target", "--", "sh", "-ec", ssh_command],
        ],
        "shutdown": "reboot",
    }


def final_install(config, password_hash, disk):
    data = base_install(config, password_hash)
    data["storage"] = {
        "config": [
            {"id": "system", "type": "disk", "ptable": "gpt", "match": {"serial": disk["udev_serial"]}, "wipe": "superblock-recursive", "preserve": False, "grub_device": False},
            {"id": "efi", "type": "partition", "device": "system", "number": 1, "size": f"{EFI_SIZE_GIB}G", "flag": "boot", "grub_device": True, "preserve": False},
            {"id": "root", "type": "partition", "device": "system", "number": 2, "size": -1, "preserve": False},
            {"id": "efi-fs", "type": "format", "volume": "efi", "fstype": "fat32", "preserve": False},
            {"id": "root-fs", "type": "format", "volume": "root", "fstype": "ext4", "label": "shuttle-root", "preserve": False},
            {"id": "root-mount", "type": "mount", "device": "root-fs", "path": "/"},
            {"id": "efi-mount", "type": "mount", "device": "efi-fs", "path": "/boot/efi"},
        ],
    }
    return data


def early_script(config, run_id, public_key):
    url = f"http://{config['server_ip']}:{config['http_port']}"
    return "\n".join(
        [
            "#!/bin/bash",
            "set -euo pipefail",
            "umask 077",
            f"expected_mac={shlex.quote(config['target_mac'])}",
            'matched=false; for f in /sys/class/net/*/address; do if [ "$(cat "$f")" = "$expected_mac" ]; then matched=true; fi; done',
            '$matched || { echo "Target MAC mismatch; installation remains stopped" >&2; exit 1; }',
            "command -v ssh-keygen >/dev/null; test -x /usr/sbin/sshd",
            "install -d -m 0700 /run/shuttle-installer",
            f"printf '%s\\n' {shlex.quote(run_id)} > /run/shuttle-installer/run-id",
            f"printf '%s\\n' {shlex.quote(public_key)} > /run/shuttle-installer/authorized_keys",
            "ssh-keygen -A",
            "install -d -m 0755 /run/sshd",
            "cat > /run/shuttle-installer/sshd_config <<'SSHD'",
            "Port 22",
            "ListenAddress 0.0.0.0",
            "HostKey /etc/ssh/ssh_host_ed25519_key",
            "AuthorizedKeysFile /run/shuttle-installer/authorized_keys",
            "StrictModes yes",
            "PasswordAuthentication no",
            "KbdInteractiveAuthentication no",
            "UsePAM yes",
            "PermitRootLogin prohibit-password",
            "AllowUsers root",
            "AllowTcpForwarding no",
            "AllowAgentForwarding no",
            "X11Forwarding no",
            "PidFile /run/shuttle-installer/sshd.pid",
            "SSHD",
            "/usr/sbin/sshd -t -f /run/shuttle-installer/sshd_config",
            "systemctl stop ssh.socket ssh.service || true",
            "systemd-run --unit=shuttle-installer-sshd --property=RuntimeMaxSec=8h /usr/sbin/sshd -D -e -f /run/shuttle-installer/sshd_config",
            f"curl -fsS --retry 3 {url}/scripts/inventory.py -o /run/shuttle-installer/inventory.py",
            "python3 /run/shuttle-installer/inventory.py > /run/shuttle-installer/inventory.json",
            f"curl -fsS --retry 3 -H 'Content-Type: application/json' --data-binary @/run/shuttle-installer/inventory.json {url}/report/{run_id}",
            "echo 'Inspection ready. No disk is authorized for installation.'",
            "while [ ! -f /run/shuttle-installer/approved ]; do sleep 2; done",
            "python3 - <<'GUARD'",
            "import hashlib,json,pathlib,subprocess",
            "r=pathlib.Path('/run/shuttle-installer');a=json.loads((r/'approval.json').read_text())",
            "assert a['run_id']==(r/'run-id').read_text().strip()",
            "assert hashlib.sha256(pathlib.Path('/autoinstall.yaml').read_bytes()).hexdigest()==a['config_sha256']",
            "s=json.loads(subprocess.check_output(['python3',str(r/'inventory.py')]))",
            "assert s['uefi'] and s['boot_id']==a['boot_id']",
            "d=[d for d in s['disks'] if d['serial'].strip()==a['serial']]",
            "assert len(d)==1 and d[0]['udev_serial']==a['udev_serial'] and d[0]['size_bytes']==a['size_bytes'] and not d[0]['mounted']",
            "GUARD",
            "",
        ]
    )


def render(run):
    c = run.config
    root = run.root
    url = f"http://{c['server_ip']}:{c['http_port']}"
    seed = f"{url}/seed/{c['target_mac'].replace(':', '-')}/"
    public = (root / "private/installer_key.pub").read_text().strip()
    script = early_script(c, run.data["run_id"], public)
    write_private(root / "http/scripts/early.sh", script)
    write_private(root / "http/scripts/inventory.py", Path(__file__).with_name("inventory.py").read_text())
    early_sha = hashlib.sha256(script.encode()).hexdigest()
    install = base_install(c, run.secret("password.hash"))
    install["early-commands"] = [
        [
            "bash",
            "-ec",
            f"curl -fsS --retry 3 {url}/scripts/early.sh -o /run/shuttle-early.sh; echo '{early_sha}  /run/shuttle-early.sh' | sha256sum -c -; bash /run/shuttle-early.sh",
        ]
    ]
    seed_root = root / "http/seed" / c["target_mac"].replace(":", "-")
    write_private(seed_root / "user-data", cloud_config(install))
    write_private(seed_root / "meta-data", f"instance-id: shuttle-{run.data['run_id']}\nlocal-hostname: {c['hostname']}\n")
    write_private(seed_root / "vendor-data", "")
    args = f"ip=dhcp cloud-config-url=/dev/null autoinstall url={url}/ubuntu/{c['iso_filename']} ds=nocloud-net;s={seed} ---"
    # iPXE and GRUB have different semicolon parsing; never share their escaping.
    write_private(root / "http/boot.ipxe", f"#!ipxe\ndhcp\nkernel {url}/ubuntu/vmlinuz initrd=initrd {args}\ninitrd {url}/ubuntu/initrd\nboot\n")
    grub = f"set timeout=3\nset default=0\nmenuentry 'Shuttle inspection (disk writes paused)' {{\n linux (http,{c['server_ip']}:{c['http_port']})/ubuntu/vmlinuz ip=dhcp cloud-config-url=/dev/null autoinstall url={url}/ubuntu/{c['iso_filename']} 'ds=nocloud-net;s={seed}' ---\n initrd (http,{c['server_ip']}:{c['http_port']})/ubuntu/initrd\n}}\n"
    grub_config = root / "tftp/grub/grub.cfg"
    write_private(grub_config, grub)
    grub_config.chmod(0o644)  # root-run dnsmasq requires other-read on served files
    interface, server, target = c["pxe_interface"], c["server_ip"], c["target_ip"]
    # Known-client-only DHCP. This is still an authority: direct cable only.
    dnsmasq = f"""port=0
interface={interface}
bind-interfaces
user=root
log-dhcp
log-facility=-
pid-file=
dhcp-leasefile=/dev/null
dhcp-range={target},{target},255.255.255.{256 - (2 ** (32 - int(c["subnet"].split("/")[1])))},1h
dhcp-host={c["target_mac"]},set:shuttle,{target},{c["hostname"]},1h
dhcp-ignore=tag:!shuttle
dhcp-option=tag:shuttle,option:router,{server}
dhcp-option=tag:shuttle,option:dns-server,{",".join(c["dns_servers"])}
dhcp-match=set:efi64,option:client-arch,7
dhcp-match=set:efi64,option:client-arch,9
dhcp-match=set:ipxe,175
dhcp-userclass=set:ipxe,iPXE
dhcp-boot=tag:ipxe,{url}/boot.ipxe
dhcp-boot=tag:!ipxe,tag:efi64,shimx64.efi,,{server}
dhcp-boot=tag:!ipxe,tag:!efi64,undionly.kpxe,,{server}
enable-tftp
tftp-root={root / "tftp"}
"""
    write_private(root / "dnsmasq.conf", dnsmasq)
    render_network(run)
    run.data["rendered"] = True
    run.save()


def render_network(run):
    c, root = run.config, run.root
    q = shlex.quote
    prefix = "shuttle-pxe-" + run.data["run_id"][:8]
    operator = pwd.getpwuid(root.stat().st_uid).pw_name
    repo = Path(__file__).resolve().parent.parent
    common = f"root={q(str(root))}\npxe={q(c['pxe_interface'])}\nuplink={q(c['uplink_interface'])}\ntarget={q(c['target_ip'] + '/32')}\nowned={q(prefix)}\n"
    carrier_config = 'carrier_config="/run/NetworkManager/conf.d/90-$owned-carrier.conf"'
    before = "\n".join(
        [
            "#!/bin/bash",
            "set -euo pipefail",
            common,
            carrier_config,
            f"cd -- {q(str(repo))}",
            'test "${1:-}" = --isolated-link-confirmed || { echo "Review the runbook and confirm a direct cable, then pass --isolated-link-confirmed" >&2; exit 2; }',
            f'{q(sys.executable)} -m shuttle_setup --config {q(str(root / "site.json"))} --state "$root" doctor',
            f'{q(sys.executable)} -m shuttle_setup --config {q(str(root / "site.json"))} --state "$root" check-assets',
            'ip -4 route get 1.1.1.1 | grep -q "dev $uplink " || { echo "Configured uplink is not the Internet route" >&2; exit 1; }',
            'test "$(cat /proc/sys/net/ipv4/ip_forward)" = 1 || { echo "Review existing routing; explicitly enable IPv4 forwarding before this script" >&2; exit 1; }',
            'test ! -f "$root/network-started" || { echo "This run already owns network state; use network-down.sh first" >&2; exit 1; }',
            'if nmcli connection show "$owned" >/dev/null 2>&1; then echo "Connection name already exists; refusing to adopt it" >&2; exit 1; fi',
            'if [[ -e "$carrier_config" || -L "$carrier_config" ]]; then echo "Carrier configuration already exists; refusing to adopt it" >&2; exit 1; fi',
            'ip -4 route show default > "$root/reports/default-route-before.txt"',
            '(set -o noclobber; : > "$root/network-started")',
            "sudo mkdir -p -- /run/NetworkManager/conf.d",
            'sudo bash -eus -- "$carrier_config" "$root/carrier.conf" <<\'CARRIER\'',
            'staged=$(mktemp "$1.XXXXXX")',
            "trap 'unlink \"$staged\"' EXIT",
            'install -m 0644 -- "$2" "$staged"',
            'ln -T -- "$staged" "$1"',
            "CARRIER",
            "sudo nmcli general reload conf",
            f'sudo nmcli connection add type ethernet ifname "$pxe" con-name "$owned" connection.autoconnect no ipv4.method manual ipv4.addresses {q(c["server_ip"] + "/" + c["subnet"].split("/")[1])} ipv4.never-default yes ipv6.method disabled',
            'sudo nmcli --wait 20 connection up "$owned" ifname "$pxe"',
            'ip -4 route show default > "$root/reports/default-route-after.txt"',
            'cmp "$root/reports/default-route-before.txt" "$root/reports/default-route-after.txt" || { echo "Default route changed; stop and recover networking" >&2; exit 1; }',
            'rule() { local table=$1 chain=$2; shift 2; if ! sudo iptables -w 5 -t "$table" -C "$chain" "$@" 2>/dev/null; then sudo iptables -w 5 -t "$table" -I "$chain" 1 "$@"; fi; }',
            'rule filter FORWARD -i "$pxe" -o "$uplink" -s "$target" -m conntrack --ctstate NEW,ESTABLISHED,RELATED -m comment --comment "$owned" -j ACCEPT',
            'rule filter FORWARD -i "$uplink" -o "$pxe" -d "$target" -m conntrack --ctstate ESTABLISHED,RELATED -m comment --comment "$owned" -j ACCEPT',
            'rule nat POSTROUTING -s "$target" -o "$uplink" -m comment --comment "$owned" -j MASQUERADE',
            "if ! sudo test -e /etc/systemd/journald@shuttle-setup.conf; then printf '[Journal]\\nSystemMaxUse=128M\\nMaxRetentionSec=7day\\n' | sudo tee /etc/systemd/journald@shuttle-setup.conf >/dev/null; fi",
            'sudo dnsmasq --test --conf-file="$root/dnsmasq.conf"',
            f'sudo systemd-run --unit="$owned-http" --property=User={q(operator)} --property=WorkingDirectory={q(str(repo))} --property=LogNamespace=shuttle-setup --property=NoNewPrivileges=yes --property=MemoryMax=256M --property=CPUQuota=25% --property=TasksMax=32 --property=RuntimeMaxSec=8h {q(sys.executable)} -m shuttle_setup --config {q(str(root / "site.json"))} --state "$root" serve',
            'sudo systemd-run --unit="$owned-dhcp" --property=LogNamespace=shuttle-setup --property=NoNewPrivileges=yes --property=MemoryMax=128M --property=CPUQuota=25% --property=TasksMax=32 --property=RuntimeMaxSec=8h /usr/sbin/dnsmasq --no-daemon --conf-file="$root/dnsmasq.conf"',
            'echo "Provisioning services started; check DHCP and HTTP logs before requesting a reboot."',
            "",
        ]
    )
    after = "\n".join(
        [
            "#!/bin/bash",
            "set -euo pipefail",
            common,
            carrier_config,
            'test -f "$root/network-started" || { echo "This run does not own any started network resources"; exit 0; }',
            'for suffix in dhcp http; do if sudo systemctl is-active --quiet "$owned-$suffix.service"; then sudo systemctl stop "$owned-$suffix.service"; fi; done',
            'rule() { local table=$1 chain=$2; shift 2; if sudo iptables -w 5 -t "$table" -C "$chain" "$@" 2>/dev/null; then sudo iptables -w 5 -t "$table" -D "$chain" "$@"; fi; }',
            'rule filter FORWARD -i "$pxe" -o "$uplink" -s "$target" -m conntrack --ctstate NEW,ESTABLISHED,RELATED -m comment --comment "$owned" -j ACCEPT',
            'rule filter FORWARD -i "$uplink" -o "$pxe" -d "$target" -m conntrack --ctstate ESTABLISHED,RELATED -m comment --comment "$owned" -j ACCEPT',
            'rule nat POSTROUTING -s "$target" -o "$uplink" -m comment --comment "$owned" -j MASQUERADE',
            'if nmcli connection show "$owned" >/dev/null 2>&1; then sudo nmcli connection delete "$owned"; fi',
            'if [[ -e "$carrier_config" || -L "$carrier_config" ]]; then',
            '    test ! -L "$carrier_config" && sudo cmp -s "$root/carrier.conf" "$carrier_config" || { echo "The carrier configuration differs; inspect it before removal" >&2; exit 1; }',
            '    sudo unlink "$carrier_config"',
            "fi",
            "sudo nmcli general reload conf",
            'rm -- "$root/network-started"',
            'echo "Removed this run\047s services, profile, carrier configuration and exact NAT rules. Review previous IPv4 forwarding settings manually."',
            "",
        ]
    )
    write_private(root / "site.json", json.dumps(c, indent=2) + "\n")
    write_private(root / "carrier.conf", f"[device-{prefix}]\nmatch-device=interface-name:{c['pxe_interface']}\nignore-carrier=yes\n")
    write_private(root / "network-up.sh", before)
    write_private(root / "network-down.sh", after)

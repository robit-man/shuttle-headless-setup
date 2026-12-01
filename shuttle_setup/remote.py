"""Pinned SSH, one-shot installation approval, and password-only verification."""

from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
import re
import shlex
import subprocess

from .core import EFI_SIZE_GIB, require, select_disk, write_private
from .render import cloud_config, final_install


def address(value):
    require(ipaddress.ip_address(value).version == 4, "Use a measured IPv4 address")
    return value


def candidate(host):
    address(host)
    result = subprocess.run(["ssh-keyscan", "-T", "5", "-t", "ed25519", host], text=True, capture_output=True, check=True)
    lines = [line for line in result.stdout.splitlines() if line and not line.startswith("#")]
    require(len(lines) == 1 and lines[0].split()[1] == "ssh-ed25519", "Expected exactly one Ed25519 host key")
    fingerprint = subprocess.check_output(["ssh-keygen", "-lf", "-"], input=lines[0] + "\n", text=True).split()[1]
    return lines[0], fingerprint


def trust(run, kind, host, fingerprint):
    require(re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", fingerprint), "Supply the full observed SHA256 host fingerprint")
    line, observed = candidate(host)
    require(observed == fingerprint, "Observed host key differs from the supplied pin")
    if kind == "installer":
        report = json.loads((run.root / "reports/installer.json").read_text())
        require(fingerprint in report.get("host_fingerprints", []), "Installer report and SSH host key disagree")
        require(run.config["target_mac"] in report["macs"], "Installer MAC does not match")
    old = run.data.get(kind + "_fingerprint")
    require(old in (None, fingerprint), "Host identity changed; investigate instead of overwriting the pin")
    path = run.root / "private" / (kind + "_known_hosts")
    previous = path.read_text() if path.exists() else ""
    if line not in previous.splitlines():
        write_private(path, previous + line + "\n")
    run.data[kind + "_fingerprint"] = fingerprint
    run.save()


def installer_ssh(run, command, payload=None):
    require(run.data.get("installer_fingerprint"), "Pin the live installer host key first")
    args = [
        "ssh",
        "-T",
        "-i",
        str(run.root / "private/installer_key"),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UserKnownHostsFile=" + str(run.root / "private/installer_known_hosts"),
        "-o",
        "ConnectTimeout=15",
        "root@" + run.config["target_ip"],
        command,
    ]
    return subprocess.run(args, input=payload, text=True, capture_output=True, check=True, timeout=45).stdout


def inspect(run):
    report = json.loads(installer_ssh(run, "python3 /run/shuttle-installer/inventory.py"))
    require(run.config["target_mac"] in report["macs"], "Live MAC mismatch")
    report.update(received_at=datetime.now(timezone.utc).isoformat(), run_id=run.data["run_id"])
    write_private(run.root / "reports/installer.json", json.dumps(report, indent=2) + "\n")
    return report


def plan(run, serial, allow_existing=False):
    report = json.loads((run.root / "reports/installer.json").read_text())
    require(report.get("run_id") == run.data["run_id"], "Inventory belongs to another run")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(report["received_at"])).total_seconds()
    require(0 <= age <= 3600, "Inventory is stale; run inspect against the pinned live installer")
    require(run.config["target_mac"] in report["macs"], "MAC mismatch")
    disk = select_disk(report, serial, allow_existing=allow_existing)
    return report, disk


def approve(run, serial, execute=False, erase_serial=None, allow_existing=False):
    report, disk = plan(run, serial, allow_existing)
    result = {"disk": disk, "layout": {"efi_gib": EFI_SIZE_GIB, "root": "remaining disk space", "swap": "Ubuntu installer default"}, "execute": execute}
    if not execute:
        return result
    require(erase_serial == serial, "--erase-serial must repeat the exact approved short serial")
    require(not run.data.get("approval_sent"), "Approval was already sent or its result is uncertain; inspect before any retry")
    fresh = inspect(run)
    require(fresh["boot_id"] == report["boot_id"], "Installer rebooted; review a fresh plan")
    current = select_disk(fresh, serial, allow_existing=allow_existing)
    require(current == disk, "Disk inventory changed since the plan; review it again")
    config = cloud_config(final_install(run.config, run.secret("password.hash"), disk))
    approval = {
        "run_id": run.data["run_id"],
        "boot_id": fresh["boot_id"],
        "serial": serial,
        "udev_serial": disk["udev_serial"],
        "size_bytes": disk["size_bytes"],
        "config_sha256": hashlib.sha256(config.encode()).hexdigest(),
    }
    payload = json.dumps({"approval": approval, "config": config})
    program = """import hashlib,json,pathlib,sys,subprocess
p=json.load(sys.stdin);a=p['approval'];r=pathlib.Path('/run/shuttle-installer')
assert (r/'run-id').read_text().strip()==a['run_id'] and not (r/'approved').exists()
s=json.loads(subprocess.check_output(['python3',str(r/'inventory.py')]))
assert s['uefi'] and s['boot_id']==a['boot_id']
d=[d for d in s['disks'] if d['serial'].strip()==a['serial']]
assert len(d)==1 and d[0]['udev_serial']==a['udev_serial'] and d[0]['size_bytes']==a['size_bytes'] and not d[0]['mounted']
assert hashlib.sha256(p['config'].encode()).hexdigest()==a['config_sha256']
pathlib.Path('/autoinstall.yaml').write_text(p['config'])
(r/'approval.json').write_text(json.dumps(a))
(r/'approved').touch(exist_ok=False)
print('Installation approved for the pinned disk')
"""
    # Mark before sending: a transport error must never automatically replay an
    # uncertain destructive request. The target also rejects a duplicate marker.
    run.data.update(approval_sent=True, install_disk=disk, phase="installation-requested")
    run.save()
    installer_ssh(run, "python3 -c " + shlex.quote(program), payload)
    return result


def password_ssh(run, host, command, sudo=False):
    address(host)
    require(run.data.get("installed_fingerprint"), "Pin the installed host identity before password login")
    password = run.secret("password")
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, (password + "\n").encode())
        os.close(write_fd)
        write_fd = None
        args = [
            "sshpass",
            "-d",
            str(read_fd),
            "ssh",
            "-T",
            "-o",
            "BatchMode=no",
            "-o",
            "PubkeyAuthentication=no",
            "-o",
            "PreferredAuthentications=password",
            "-o",
            "NumberOfPasswordPrompts=1",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "UserKnownHostsFile=" + str(run.root / "private/installed_known_hosts"),
            "-o",
            "ConnectTimeout=15",
            run.config["username"] + "@" + host,
            command,
        ]
        result = subprocess.run(args, input=password + "\n" if sudo else "", text=True, capture_output=True, pass_fds=(read_fd,), timeout=60)
        require(result.returncode == 0, "Password SSH/sudo check failed; credentials will not be published as successful")
        return result.stdout
    finally:
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)


VERIFY_PROGRAM = r"""
import json,os,pathlib,platform,pwd,subprocess,tempfile
def out(args):return subprocess.check_output(args,text=True).strip()
account=pwd.getpwnam(OPERATOR)
release=platform.freedesktop_os_release()
assert release.get('ID')=='ubuntu' and release.get('VERSION_ID')=='24.04','Unexpected installed operating system'
macs=[p.read_text().strip().lower() for p in pathlib.Path('/sys/class/net').glob('*/address')]
assert EXPECTED_MAC in macs
assert pathlib.Path('/sys/firmware/efi').is_dir()
source=out(['findmnt','-n','-o','SOURCE','/'])
ancestors=json.loads(out(['lsblk','--inverse','--tree','--json','-o','NAME,TYPE,SERIAL',source]))['blockdevices']
def walk(xs):
 for x in xs:
  yield x
  yield from walk(x.get('children',[]))
assert any(x['type']=='disk' and (x.get('serial') or '').strip()==ROOT_SERIAL for x in walk(ancestors))
assert out(['findmnt','-n','-o','FSTYPE','/'])=='ext4'
home=pathlib.Path(account.pw_dir)
assert home.is_dir() and home.stat().st_uid==account.pw_uid,'Operator home directory is missing or has the wrong owner'
child=os.fork()
if child==0:
 try:
  os.setgroups([]);os.setgid(account.pw_gid);os.setuid(account.pw_uid)
  fd,name=tempfile.mkstemp(prefix='shuttle-check-',dir=home)
  try:
   os.write(fd,b'shuttle-storage-verification');os.fsync(fd);os.close(fd)
   assert pathlib.Path(name).read_bytes()==b'shuttle-storage-verification'
  finally:pathlib.Path(name).unlink(missing_ok=True)
  os._exit(0)
 except BaseException:os._exit(1)
assert os.waitpid(child,0)[1]==0,'Home directory write/fsync/read failed as the operator account'
settings=dict(x.split(' ',1) for x in out(['/usr/sbin/sshd','-T','-C',f'user={OPERATOR},host=shuttle,addr=127.0.0.1']).splitlines())
assert settings['passwordauthentication']=='yes'
failed=json.loads(out(['systemctl','--failed','--no-legend','--output=json']))
assert not failed, 'Failed systemd units require review before handoff'
root_space=os.statvfs('/')
home_space=os.statvfs(home)
print(json.dumps({'machine_id':pathlib.Path('/etc/machine-id').read_text().strip(),'root_serial':ROOT_SERIAL,'root_total_bytes':root_space.f_blocks*root_space.f_frsize,'root_available_bytes':root_space.f_bavail*root_space.f_frsize,'home_available_bytes':home_space.f_bavail*home_space.f_frsize,'uefi':True,'root_source':source,'password_login':True,'failed_units':0,'os':release.get('PRETTY_NAME'),'hostname':out(['hostname']),'kernel':out(['uname','-r'])}))
"""


def verify(run, host):
    require(run.data.get("install_disk"), "No approved system-disk identity is recorded")
    serial = run.data["install_disk"]["serial"]
    preamble = f"OPERATOR={run.config['username']!r}\nEXPECTED_MAC={run.config['target_mac']!r}\nROOT_SERIAL={serial!r}\n"
    result = json.loads(password_ssh(run, host, "sudo -S -p '' python3 -c " + shlex.quote(preamble + VERIFY_PROGRAM), sudo=True))
    expected_machine = run.data.get("machine_id")
    require(expected_machine in (None, result["machine_id"]), "Machine ID changed; do not hand off access")
    run.data.update(machine_id=result["machine_id"], verified_host=host, verified_at=datetime.now(timezone.utc).isoformat(), phase="verified")
    run.save()
    write_private(run.root / "reports/verification.json", json.dumps(result, indent=2) + "\n")
    return result


def credentials(run):
    require(run.data.get("phase") == "verified" and run.data.get("verified_host"), "Verify password-only SSH, machine identity and storage before handing off credentials")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(run.data["verified_at"])).total_seconds()
    require(0 <= age <= 3600, "Verification is stale; verify the current address and password before handing off")
    return {
        "host": run.data["verified_host"],
        "username": run.config["username"],
        "password": run.secret("password"),
        "command": f"ssh {run.config['username']}@{run.data['verified_host']}",
        "machine_id": run.data["machine_id"],
        "host_fingerprint": run.data["installed_fingerprint"],
        "verified_at": run.data["verified_at"],
    }

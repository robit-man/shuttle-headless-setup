"""Explicit phases: inspect, approve a disk, verify, then disclose access."""

import argparse
import ipaddress
import json
from pathlib import Path
import shutil
import subprocess
import sys

from . import assets, httpd, remote
from .core import Run, SetupError, initialize, load_config
from .render import render


def doctor(config):
    commands = ("python3", "openssl", "ssh", "ssh-keygen", "ssh-keyscan", "sshpass", "curl", "gpgv", "xorriso", "dnsmasq", "ip", "nmcli", "iptables", "tcpdump", "systemd-run")
    checks = {"tools": {name: bool(shutil.which(name)) for name in commands}}
    checks["interfaces"] = {name: Path("/sys/class/net", config[name]).exists() for name in ("pxe_interface", "uplink_interface")}
    nic = Path("/sys/class/net", config["pxe_interface"])
    checks["pxe_physical_ethernet"] = (nic / "device").exists() and not (nic / "wireless").exists()
    checks["keyring"] = Path(config["signing_keyring"]).expanduser().is_file()
    if shutil.which("ip"):
        route = subprocess.run(["ip", "-4", "route", "get", "1.1.1.1"], text=True, capture_output=True)
        checks["uplink_is_default"] = route.returncode == 0 and f"dev {config['uplink_interface']} " in route.stdout
        routes = subprocess.run(["ip", "-json", "-4", "route", "show"], text=True, capture_output=True, check=True)
        subnet = ipaddress.ip_network(config["subnet"])
        checks["subnet_no_overlap"] = not any(
            route.get("dst", "default") != "default" and route.get("dev") != config["pxe_interface"] and subnet.overlaps(ipaddress.ip_network(route["dst"], strict=False))
            for route in json.loads(routes.stdout)
        )
    else:
        checks["uplink_is_default"] = False
        checks["subnet_no_overlap"] = False
    checks["passed"] = (
        all(checks["tools"].values())
        and all(checks["interfaces"].values())
        and all(checks[k] for k in ("keyring", "uplink_is_default", "subnet_no_overlap", "pxe_physical_ethernet"))
    )
    return checks


def parser():
    result = argparse.ArgumentParser(description="Headless Shuttle Ubuntu setup. No disk or network changes happen by default.")
    result.add_argument("--config", default="site.json")
    result.add_argument("--state", default=".state")
    sub = result.add_subparsers(dest="command", required=True)
    for command in ("init", "doctor", "render", "check-assets", "serve", "inspect", "credentials", "status"):
        sub.add_parser(command)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--iso-cache", help="Verify and copy an existing ISO instead of downloading it")
    scan = sub.add_parser("scan")
    scan.add_argument("--host", required=True)
    trust = sub.add_parser("trust")
    trust.add_argument("--host", required=True)
    trust.add_argument("--kind", choices=("installer", "installed"), required=True)
    trust.add_argument("--fingerprint", required=True)
    for command in ("plan", "install"):
        item = sub.add_parser(command)
        item.add_argument("--disk-serial", required=True)
        item.add_argument("--allow-existing-data", action="store_true")
        if command == "install":
            item.add_argument("--execute", action="store_true")
            item.add_argument("--erase-serial")
    verify = sub.add_parser("verify")
    verify.add_argument("--host", required=True)
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "doctor":
            report = doctor(config)
            print(json.dumps(report, indent=2))
            return 0 if report["passed"] else 1
        if args.command == "init":
            run = initialize(args.state, config)
            print("Private run initialized. Credentials will be displayed only after successful verification.")
            return 0
        run = Run(args.state, config)
        if args.command == "fetch":
            assets.prepare(run, args.iso_cache)
            print("Ubuntu signature, ISO checksum and boot asset receipt verified.")
        elif args.command == "check-assets":
            assets.check(run)
            print("Every recorded boot asset matches its SHA-256 receipt.")
        elif args.command == "render":
            render(run)
            print("Inspection seed and reviewable network scripts rendered. Nothing was started or formatted.")
        elif args.command == "serve":
            httpd.serve(run)
        elif args.command == "scan":
            _, fingerprint = remote.candidate(args.host)
            print("Candidate only; correlate with the physical link and MAC before trusting:", fingerprint)
        elif args.command == "trust":
            remote.trust(run, args.kind, args.host, args.fingerprint)
            print("Host key pinned for this run.")
        elif args.command == "inspect":
            print(json.dumps(remote.inspect(run), indent=2))
        elif args.command in ("plan", "install"):
            print(
                json.dumps(
                    remote.approve(
                        run, args.disk_serial, execute=getattr(args, "execute", False), erase_serial=getattr(args, "erase_serial", None), allow_existing=args.allow_existing_data
                    ),
                    indent=2,
                )
            )
        elif args.command == "verify":
            print(json.dumps(remote.verify(run, args.host), indent=2))
        elif args.command == "credentials":
            result = remote.credentials(run)
            print("Password-only SSH and storage verification passed.")
            print(f"SSH: {result['command']}\nUsername: {result['username']}\nPassword: {result['password']}")
            print(f"Machine ID: {result['machine_id']}\nHost fingerprint: {result['host_fingerprint']}")
        elif args.command == "status":
            print(json.dumps({key: value for key, value in run.data.items() if key != "config_digest"}, indent=2))
        return 0
    except (SetupError, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        # Do not echo captured process input or a private password/hash.
        if isinstance(error, subprocess.SubprocessError):
            print("STOP: external command failed; inspect its phase before retrying. No successful credential handoff was issued.", file=sys.stderr)
        else:
            print(f"STOP: {error}", file=sys.stderr)
        return 1

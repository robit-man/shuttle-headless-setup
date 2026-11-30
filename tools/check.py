#!/usr/bin/env python3
"""Release checks with no live target, disk formatting or network changes."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shuttle_setup.core import initialize, load_config  # noqa: E402
from shuttle_setup.render import cloud_config, final_install, render  # noqa: E402
from tools.check_publication import candidates  # noqa: E402


SCHEMA_URL = "https://raw.githubusercontent.com/canonical/subiquity/bb8c9d1d1f1016f67e3b740c364cf671a61adb2e/autoinstall-schema.json"
SCHEMA_SHA256 = "beb72fefb590af5dfaaa615f6836c56fd74451f31b21dca631cb8c414f45a2ae"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def documentation_links():
    public = set(candidates(ROOT))
    for required in ("AGENTS.md", "README.md", "examples/site.json", "shuttle", "docs/AGENT-START.md"):
        if required not in public:
            raise RuntimeError(f"Required clone artifact is missing or ignored: {required}")
    for name in candidates(ROOT):
        if not name.endswith(".md"):
            continue
        p = ROOT / name
        for target in re.findall(r"(?<!!)\[[^\]]*\]\(([^\s)]+)\)", p.read_text()):
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not (p.parent / target).is_file():
                raise RuntimeError(f"Broken local documentation link: {name} -> {target}")
    print("Local documentation links passed.", flush=True)


def schema_validation():
    import jsonschema

    data = urllib.request.urlopen(SCHEMA_URL, timeout=30).read(1024 * 1024)
    if hashlib.sha256(data).hexdigest() != SCHEMA_SHA256:
        raise RuntimeError("Canonical schema SHA-256 differs from the recorded revision")
    schema = json.loads(data)
    with tempfile.TemporaryDirectory(prefix="shuttle-schema-") as folder:
        config = load_config(ROOT / "examples/site.json")
        state = initialize(Path(folder) / "run", config)
        render(state)
        seed = (state.root / "http/seed/02-11-22-33-44-55/user-data").read_text().split("\n", 1)[1]
        jsonschema.validate(json.loads(seed)["autoinstall"], schema)
        final = final_install(config, state.secret("password.hash"), {"udev_serial": "Vendor_ActualSerial_1"})
        jsonschema.validate(json.loads(cloud_config(final).split("\n", 1)[1])["autoinstall"], schema)
    print("Inspection and final seeds passed the pinned Canonical schema.", flush=True)


def main():
    run(sys.executable, "-m", "ruff", "check", "shuttle_setup", "tools", "tests", "shuttle")
    run(sys.executable, "-m", "ruff", "format", "--check", "shuttle_setup", "tools", "tests", "shuttle")
    run(sys.executable, "-m", "compileall", "-q", "shuttle_setup", "tools", "tests")
    run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v")
    documentation_links()
    schema_validation()
    run(sys.executable, "tools/check_publication.py")
    print("PASS: package checks complete. No physical setup test is implied.", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Install a built wheel into a clean temporary venv and test its entry point."""

from pathlib import Path
import subprocess
import tempfile
import venv


root = Path(__file__).resolve().parent.parent
wheels = sorted((root / "dist").glob("*.whl"))
if len(wheels) != 1:
    raise SystemExit("Build exactly one current wheel before the install smoke check")
with tempfile.TemporaryDirectory(prefix="shuttle-wheel-") as folder:
    env = Path(folder) / "venv"
    venv.EnvBuilder(with_pip=True).create(env)
    subprocess.run([str(env / "bin/pip"), "install", "--no-deps", str(wheels[0])], check=True)
    subprocess.run([str(env / "bin/shuttle-setup"), "--help"], cwd=folder, check=True)
print("Fresh wheel installation and CLI entry point passed.")

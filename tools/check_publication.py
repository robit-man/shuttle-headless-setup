#!/usr/bin/env python3
"""Reject private run material and credentials from publication candidates."""

from pathlib import Path
import re
import subprocess
import sys


PATTERNS = (
    re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(rb"\$6\$[A-Za-z0-9./]{8,}\$[A-Za-z0-9./]{40,}"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(rb"https?://[a-z0-9-]+\.trycloudflare\.com"),
    re.compile(rb"ssh-ed25519 AAAA[A-Za-z0-9+/]{30,}"),
)


def candidates(root):
    result = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=root, capture_output=True)
    if result.returncode == 0:
        return sorted(set(name for name in result.stdout.decode().split("\0") if name))
    ignored = {".git", ".venv", "__pycache__", ".ruff_cache", "build", "dist"}
    return [str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and not any(part in ignored or part.startswith(".state") for part in p.relative_to(root).parts)]


def inspect(root, names):
    failures = []
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            failures.append((name, "unsafe path"))
            continue
        if any(part.startswith(".state") or part in ("private", "logs", "__pycache__", ".venv") for part in relative.parts):
            failures.append((name, "private/runtime path"))
            continue
        if name == "site.json" or relative.name.startswith(".env") or relative.suffix.lower() in (".iso", ".img", ".qcow2", ".pem", ".key"):
            failures.append((name, "private configuration, key or image"))
            continue
        path = root / relative
        if path.is_symlink():
            failures.append((name, "publication symlinks require explicit review"))
            continue
        if not path.is_file():
            continue
        if path.stat().st_size > 2 * 1024 * 1024:
            failures.append((name, "unexpected large artifact"))
            continue
        data = path.read_bytes()
        if any(pattern.search(data) for pattern in PATTERNS):
            failures.append((name, "credential/key/handoff material"))
    return failures


def main():
    root = Path(__file__).resolve().parent.parent
    failures = inspect(root, candidates(root))
    for name, reason in failures:
        # Never echo the secret itself.
        print(f"FAIL {name}: {reason}")
    if failures:
        return 1
    print("Publication scan passed: no private run files, credentials or images.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

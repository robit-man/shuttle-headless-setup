# Contributing

Keep this a reusable Shuttle setup package. Application deployments, credentials,
raw machine inventories and third-party installer images do not belong here.
`AGENTS.md` is the canonical agent policy.

## Local checks

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/check.py
.venv/bin/python -m build --no-isolation
```

The check runner needs `bash`, `openssl`, `ssh-keygen` and `dnsmasq` for generated
script/config checks. On Ubuntu, install `dnsmasq-base` rather than enabling a
global DHCP daemon. Schema validation downloads one small file from a fixed
Canonical commit and verifies its pinned SHA-256.

The Python runtime itself uses the standard library; the optional installed CLI
also needs the documented system tools. The clone-local `./shuttle` entry point
requires no package installation. A wheel is useful for tooling/validation;
keep the repository checkout for its runbooks and generated systemd service path.

## Changes and review

Use focused conventional commits. Explain the concrete behavior changed,
validation performed and physical checks not available. Include a regression
test for a new destructive/network/identity failure mode. Do not remove checks
to make a test pass, hide failures, or claim hardware verification from fixtures.

The initial owner publication is a direct commit to `main`. Subsequent external
changes should use a focused PR. Wait for CI to pass before declaring delivery.
Do not include tool attribution or coauthor trailers for automation.

`tools/check_publication.py` rejects private state, credential material, installer
images, unexpected large files and unsafe paths. Review the staged file list
before publishing; a scanner complements rather than replaces review.

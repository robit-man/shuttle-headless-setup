# Public package validation — 2026-11-30

Validation was performed against the repository contents on the provisioning
workstation, without connecting to the relocated Shuttle.

| Check | Result |
| --- | --- |
| Python syntax and Ruff checks | PASS |
| Unit/protocol/safety tests | PASS — 38 tests |
| Generated early/network shell scripts | PASS — `bash -n` |
| Generated DHCP/TFTP configuration | PASS — `dnsmasq --test` |
| Inspection and final autoinstall documents | PASS — official hash-pinned Canonical schema |
| Private-state/key/image publication exclusions | PASS |
| Local documentation links | PASS |
| Source and wheel build | PASS |
| Fresh-environment wheel install and CLI | PASS |
| New physical end-to-end installation | NOT RUN — original hardware was elsewhere |

Commands used:

```bash
.venv/bin/python tools/check.py
.venv/bin/python -m build --no-isolation
.venv/bin/python tools/wheel-smoke.py
```

GitHub Actions runs these checks on Python 3.10 and 3.12 for each push and pull
request. The workflow pins its actions to commit hashes. Current CI results are
available in the repository's Actions tab; this report does not turn a software
check into a physical-hardware verification claim.

The schema source and SHA-256 are recorded in `tools/check.py`. The release
gate verifies that hash before checking both generated configurations. Test
credentials are ephemeral, generated in temporary directories and removed by
test cleanup. No real password, private key, live inventory or installer image
is in the repository or distribution.

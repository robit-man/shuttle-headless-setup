from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from shuttle_setup.core import initialize, load_config, write_private


ROOT = Path(__file__).resolve().parent.parent


def sample_disk(**changes):
    result = {
        "path": "/dev/nvme1n1",
        "serial": "OS-SERIAL",
        "udev_serial": "Vendor_NVMe_OS-SERIAL_1",
        "size_bytes": 1000204886016,
        "model": "Same Model",
        "has_children": False,
        "mounted": False,
        "signatures": [],
    }
    result.update(changes)
    return result


def report(run, **changes):
    result = {
        "uefi": True,
        "boot_id": "fixture-boot",
        "run_id": run.data["run_id"],
        "received_at": datetime.now(timezone.utc).isoformat(),
        "macs": [run.config["target_mac"]],
        "disks": [sample_disk()],
        "host_fingerprints": ["SHA256:" + "A" * 43],
    }
    result.update(changes)
    return result


class RunTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shuttle-test-")
        self.addCleanup(self.temp.cleanup)
        self.config = load_config(ROOT / "examples/site.json")
        self.run = initialize(Path(self.temp.name) / "run", self.config)

    def inventory(self, **changes):
        data = report(self.run, **changes)
        write_private(self.run.root / "reports/installer.json", json.dumps(data))
        return data

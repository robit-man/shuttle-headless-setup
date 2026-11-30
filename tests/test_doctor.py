import json
from pathlib import Path
import subprocess
from unittest import mock
import unittest

from shuttle_setup.cli import doctor
from shuttle_setup.core import SetupError, load_config
from tests.support import ROOT


class DoctorTests(unittest.TestCase):
    def config(self):
        return load_config(ROOT / "examples/site.json")

    def check(self, routes):
        config = self.config()

        def command(args, **kwargs):
            result = json.dumps(routes) if "-json" in args else f"1.1.1.1 via 192.168.1.1 dev {config['uplink_interface']} src 192.168.1.2\n"
            return subprocess.CompletedProcess(args, 0, result)

        with (
            mock.patch("shutil.which", return_value="/fixture/tool"),
            mock.patch.object(Path, "exists", autospec=True, side_effect=lambda path: path.name != "wireless"),
            mock.patch.object(Path, "is_file", return_value=True),
            mock.patch("subprocess.run", side_effect=command),
        ):
            return doctor(config)

    def test_overlapping_lan_subnet_blocks_provisioner(self):
        result = self.check([{"dst": "192.168.77.0/24", "dev": "wlan0"}])
        self.assertFalse(result["subnet_no_overlap"])
        self.assertFalse(result["passed"])

    def test_unrelated_lan_and_default_route_are_compatible(self):
        result = self.check([{"dst": "default", "dev": "wlan0"}, {"dst": "192.168.1.0/24", "dev": "wlan0"}])
        self.assertTrue(result["passed"])

    def test_same_interface_and_multicast_mac_are_rejected(self):
        data = self.config()
        with mock.patch("pathlib.Path.read_text", return_value=json.dumps({**data, "pxe_interface": "wlan0"})):
            with self.assertRaises(SetupError):
                load_config("fixture")
        with mock.patch("pathlib.Path.read_text", return_value=json.dumps({**data, "target_mac": "ff:ff:ff:ff:ff:ff"})):
            with self.assertRaises(SetupError):
                load_config("fixture")

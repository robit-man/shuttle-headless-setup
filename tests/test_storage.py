import copy
import importlib.util
from pathlib import Path
import unittest

from shuttle_setup.core import EFI_SIZE_GIB, MIN_ROOT_BYTES, SetupError, select_disk
from shuttle_setup.inventory import walk
from shuttle_setup.render import final_install
from tests.support import RunTest, sample_disk


class DiskTests(RunTest):
    def test_device_indices_and_identical_models_do_not_select_the_disk(self):
        data = self.inventory(disks=[sample_disk(path="/dev/nvme0n1", serial="OTHER", udev_serial="Other_1"), sample_disk()])
        selected = select_disk(data, "OS-SERIAL")
        self.assertEqual(selected["path"], "/dev/nvme1n1")
        seed = final_install(self.config, self.run.secret("password.hash"), selected)
        self.assertEqual(seed["storage"]["config"][0]["match"], {"serial": "Vendor_NVMe_OS-SERIAL_1"})
        self.assertNotIn("/dev/nvme1n1", str(seed))

    def test_root_fills_remaining_space_on_a_smaller_disk(self):
        data = self.inventory(disks=[sample_disk(size_bytes=32 * 1024**3)])
        disk = select_disk(data, "OS-SERIAL")
        actions = final_install(self.config, self.run.secret("password.hash"), disk)["storage"]["config"]
        self.assertEqual([(action["id"], action["size"]) for action in actions if action["type"] == "partition"], [("efi", f"{EFI_SIZE_GIB}G"), ("root", -1)])
        self.assertEqual([action["path"] for action in actions if action["type"] == "mount"], ["/", "/boot/efi"])

    def test_sysfs_padding_is_stripped_but_udev_namespace_suffix_is_preserved(self):
        data = self.inventory(disks=[sample_disk(serial="  OS-SERIAL  ")])
        self.assertEqual(select_disk(data, "OS-SERIAL")["udev_serial"], "Vendor_NVMe_OS-SERIAL_1")

    def test_mounts_even_with_existing_data_acknowledgment_are_blocked(self):
        with self.assertRaises(SetupError):
            select_disk(self.inventory(disks=[sample_disk(mounted=True)]), "OS-SERIAL", allow_existing=True)

    def test_children_and_signatures_need_explicit_existing_data_scope(self):
        for field, value in (("has_children", True), ("signatures", [{"type": "gpt"}])):
            with self.subTest(field=field):
                data = self.inventory(disks=[sample_disk(**{field: value})])
                with self.assertRaises(SetupError):
                    select_disk(data, "OS-SERIAL")
                self.assertEqual(select_disk(data, "OS-SERIAL", allow_existing=True)["serial"], "OS-SERIAL")

    def test_ambiguous_identity_and_legacy_mode_fail_closed(self):
        variants = [
            self.inventory(uefi=False),
            self.inventory(disks=[sample_disk(), sample_disk(path="/dev/nvme2n1")]),
            self.inventory(disks=[sample_disk(udev_serial="")]),
            self.inventory(disks=[sample_disk(size_bytes=EFI_SIZE_GIB * 1024**3 + MIN_ROOT_BYTES - 1)]),
        ]
        for data in variants:
            with self.subTest(data=data), self.assertRaises(SetupError):
                select_disk(data, "OS-SERIAL")

    def test_nested_child_mount_is_visible(self):
        disk = {"mountpoints": [None], "children": [{"mountpoints": ["/mounted"], "children": []}]}
        self.assertTrue(any(any(item.get("mountpoints") or []) for item in walk(disk)))


class SecondaryTests(unittest.TestCase):
    def test_secondary_rejects_root_and_nonblank_disks(self):
        spec = importlib.util.spec_from_file_location("data_disk", Path(__file__).resolve().parent.parent / "tools/prepare-data-disk.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        good = {"type": "disk", "serial": "NEW", "path": "/dev/nvme0n1", "size": 1000204886016, "mountpoints": [None]}
        self.assertEqual(module.secondary_disk([good], "NEW", "OS")["serial"], "NEW")
        with self.assertRaises(SetupError):
            module.secondary_disk([good], "NEW", "NEW")
        for value in ({"children": [{"type": "part"}]}, {"mountpoints": ["/"]}):
            changed = copy.deepcopy(good)
            changed.update(value)
            with self.assertRaises(SetupError):
                module.secondary_disk([changed], "NEW", "OS")

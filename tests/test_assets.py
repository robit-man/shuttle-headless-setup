import hashlib
import json
import subprocess
from unittest import mock

from shuttle_setup import assets
from shuttle_setup.core import SetupError, write_private
from tests.support import RunTest


class AssetTests(RunTest):
    def test_invalid_signature_stops_before_any_iso_download(self):
        def download(url, path, limit):
            path.write_text("fixture")

        with (
            mock.patch.object(assets, "download", side_effect=download) as fetch,
            mock.patch("pathlib.Path.is_file", return_value=True),
            mock.patch.object(assets.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "gpgv")),
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                assets.prepare(self.run)
        self.assertEqual(len(fetch.call_args_list), 2)
        self.assertTrue(all(".iso" not in args.args[0] for args in fetch.call_args_list))

    def test_hash_must_match_exact_authenticated_filename_once(self):
        value = "a" * 64
        self.assertEqual(assets.expected_hash(value + " *image.iso\n", "image.iso"), value)
        for manifest in (value + " *another.iso\n", (value + " *image.iso\n") * 2):
            with self.assertRaises(SetupError):
                assets.expected_hash(manifest, "image.iso")

    def test_changed_asset_is_rejected(self):
        path = self.run.root / "http/boot.ipxe"
        path.write_bytes(b"original")
        receipt = {"signature_verified": True, "files": {"http/boot.ipxe": hashlib.sha256(b"original").hexdigest()}}
        write_private(self.run.root / "reports/assets.json", json.dumps(receipt))
        assets.check(self.run)
        path.write_bytes(b"modified")
        with self.assertRaises(SetupError):
            assets.check(self.run)

    def test_asset_receipt_cannot_escape_the_run(self):
        write_private(self.run.root / "reports/assets.json", json.dumps({"signature_verified": True, "files": {"../outside": "a" * 64}}))
        with self.assertRaises(SetupError):
            assets.check(self.run)

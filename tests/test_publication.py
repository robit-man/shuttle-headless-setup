from pathlib import Path
import tempfile
import unittest

from tools.check_publication import inspect


class PublicationTests(unittest.TestCase):
    def test_rejects_private_run_and_key_without_echoing_secret(self):
        with tempfile.TemporaryDirectory(prefix="shuttle-publish-") as folder:
            root = Path(folder)
            (root / "oops.txt").write_text("-----BEGIN " + "OPENSSH PRIVATE KEY-----\nfixture")
            failures = inspect(root, ["oops.txt", ".state/private/password", "site.json"])
            self.assertEqual(len(failures), 3)
            self.assertNotIn("fixture", str(failures))

    def test_safe_template_is_allowed(self):
        with tempfile.TemporaryDirectory(prefix="shuttle-publish-") as folder:
            root = Path(folder)
            (root / "README.md").write_text("Run ./shuttle credentials after verifying password login.")
            self.assertEqual(inspect(root, ["README.md"]), [])

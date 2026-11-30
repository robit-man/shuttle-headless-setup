import json
import threading
import urllib.error
import urllib.request

from shuttle_setup.httpd import server
from tests.support import RunTest, report


class HttpTests(RunTest):
    def setUp(self):
        super().setUp()
        self.run.config["target_ip"] = "127.0.0.1"
        self.server = server(self.run, ("127.0.0.1", 0))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.url = "http://127.0.0.1:" + str(self.server.server_address[1])

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def test_static_boot_file_served(self):
        (self.run.root / "http/boot.ipxe").write_text("fixture boot file")
        with urllib.request.urlopen(self.url + "/boot.ipxe", timeout=3) as response:
            self.assertEqual(response.read(), b"fixture boot file")

    def test_private_path_and_symlink_escape_are_not_served(self):
        (self.run.root / "http/leak").symlink_to(self.run.root / "private/password")
        for path in ("/%2e%2e/private/password", "/leak", "/"):
            with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(self.url + path, timeout=3)
            self.assertIn(error.exception.code, (403, 404))

    def test_expected_inventory_is_bounded_and_received(self):
        body = json.dumps(report(self.run)).encode()
        request = urllib.request.Request(self.url + "/report/" + self.run.data["run_id"], data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 204)
        saved = json.loads((self.run.root / "reports/installer.json").read_text())
        self.assertEqual(saved["run_id"], self.run.data["run_id"])
        self.assertEqual((self.run.root / "reports/installer.json").stat().st_mode & 0o077, 0)

    def test_wrong_mac_and_oversize_report_are_rejected(self):
        path = self.url + "/report/" + self.run.data["run_id"]
        for body, code in ((json.dumps(report(self.run, macs=["02:00:00:00:00:01"])).encode(), 400), (b"x" * (128 * 1024 + 1), 413)):
            request = urllib.request.Request(path, data=body)
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(error.exception.code, code)

    def test_wrong_peer_is_rejected(self):
        self.run.config["target_ip"] = "127.0.0.2"
        request = urllib.request.Request(self.url + "/report/" + self.run.data["run_id"], data=b"{}")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(error.exception.code, 403)

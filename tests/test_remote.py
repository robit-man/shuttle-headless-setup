from datetime import datetime, timedelta, timezone
import os
import subprocess
from unittest import mock

from shuttle_setup import remote
from shuttle_setup.core import Run, SetupError, initialize
from tests.support import RunTest, sample_disk


class ApprovalTests(RunTest):
    def test_read_only_plan_never_sends_a_remote_command(self):
        self.inventory()
        with mock.patch.object(remote, "installer_ssh") as ssh:
            result = remote.approve(self.run, "OS-SERIAL")
        self.assertFalse(result["execute"])
        ssh.assert_not_called()
        self.assertNotIn("approval_sent", self.run.data)

    def test_stale_inventory_requires_reinspection(self):
        self.inventory(received_at=(datetime.now(timezone.utc) - timedelta(hours=2)).isoformat())
        with self.assertRaises(SetupError):
            remote.plan(self.run, "OS-SERIAL")

    def test_changed_boot_or_disk_blocks_execution(self):
        initial = self.inventory()
        for changes in ({"boot_id": "different"}, {"disks": [sample_disk(size_bytes=1000204000000)]}):
            fresh = {**initial, **changes}
            with self.subTest(changes=changes), mock.patch.object(remote, "inspect", return_value=fresh), mock.patch.object(remote, "installer_ssh") as ssh:
                with self.assertRaises(SetupError):
                    remote.approve(self.run, "OS-SERIAL", True, "OS-SERIAL")
                ssh.assert_not_called()

    def test_uncertain_destructive_request_is_not_replayed_after_resume(self):
        initial = self.inventory()
        with mock.patch.object(remote, "inspect", return_value=initial), mock.patch.object(remote, "installer_ssh", side_effect=subprocess.TimeoutExpired("ssh", 45)):
            with self.assertRaises(subprocess.TimeoutExpired):
                remote.approve(self.run, "OS-SERIAL", True, "OS-SERIAL")
        resumed = Run(self.run.root, self.config)
        with mock.patch.object(remote, "installer_ssh") as ssh, self.assertRaises(SetupError):
            remote.approve(resumed, "OS-SERIAL", True, "OS-SERIAL")
        ssh.assert_not_called()


class AccessTests(RunTest):
    def test_credential_handoff_requires_recent_success(self):
        with self.assertRaises(SetupError):
            remote.credentials(self.run)
        self.run.data.update(phase="verified", verified_host="192.168.77.2", verified_at="2020-01-01T00:00:00+00:00")
        with self.assertRaises(SetupError):
            remote.credentials(self.run)

    def test_password_is_random_private_and_init_does_not_overwrite_it(self):
        password = self.run.secret("password")
        self.assertGreaterEqual(len(password), 24)
        self.assertEqual((self.run.root / "private/password").stat().st_mode & 0o077, 0)
        with self.assertRaises(SetupError):
            initialize(self.run.root, self.config)
        self.assertEqual(self.run.secret("password"), password)

    def test_password_auth_disables_keys_and_keeps_password_out_of_arguments(self):
        self.run.data["installed_fingerprint"] = "SHA256:" + "A" * 43
        password = self.run.secret("password")

        def invoke(args, **kwargs):
            self.assertIn("PubkeyAuthentication=no", args)
            self.assertIn("PreferredAuthentications=password", args)
            self.assertNotIn(password, " ".join(args))
            self.assertEqual(os.read(kwargs["pass_fds"][0], 128).decode().strip(), password)
            return subprocess.CompletedProcess(args, 0, "verified")

        with mock.patch.object(remote.subprocess, "run", side_effect=invoke):
            self.assertEqual(remote.password_ssh(self.run, "192.168.77.2", "true"), "verified")

    def test_failed_password_check_cannot_produce_a_successful_handoff(self):
        self.run.data["installed_fingerprint"] = "SHA256:" + "A" * 43
        self.run.data["install_disk"] = sample_disk()
        with mock.patch.object(remote.subprocess, "run", return_value=subprocess.CompletedProcess([], 255, "", "failed")):
            with self.assertRaises(SetupError):
                remote.verify(self.run, "192.168.77.2")
        with self.assertRaises(SetupError):
            remote.credentials(self.run)

    def test_changed_host_pin_is_never_silently_replaced(self):
        self.run.data["installed_fingerprint"] = "SHA256:" + "A" * 43
        new = "SHA256:" + "B" * 43
        with mock.patch.object(remote, "candidate", return_value=("host ssh-ed25519 fixture", new)), self.assertRaises(SetupError):
            remote.trust(self.run, "installed", "192.168.77.2", new)
        self.assertFalse((self.run.root / "private/installed_known_hosts").exists())

    def test_installer_pin_must_agree_with_inventory(self):
        self.inventory()
        new = "SHA256:" + "B" * 43
        with mock.patch.object(remote, "candidate", return_value=("host ssh-ed25519 fixture", new)), self.assertRaises(SetupError):
            remote.trust(self.run, "installer", "192.168.77.2", new)

    def test_successful_handoff_contains_real_run_values(self):
        self.run.data.update(
            phase="verified", verified_host="192.168.77.2", verified_at=datetime.now(timezone.utc).isoformat(), machine_id="a" * 32, installed_fingerprint="SHA256:" + "A" * 43
        )
        self.assertEqual(remote.credentials(self.run)["password"], self.run.secret("password"))

    def test_remote_verifier_program_compiles(self):
        compile("OPERATOR='shuttle'\nEXPECTED_MAC='fixture'\nROOT_SERIAL='fixture'\n" + remote.VERIFY_PROGRAM, "remote-verification", "exec")

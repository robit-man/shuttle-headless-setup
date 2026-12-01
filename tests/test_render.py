import json
import shutil
import subprocess

from shuttle_setup.core import Run, SetupError
from shuttle_setup.render import render
from tests.support import RunTest


class RenderTests(RunTest):
    def test_render_never_places_plaintext_password_or_private_key_in_http(self):
        render(self.run)
        password = self.run.secret("password")
        contents = "".join(p.read_text() for p in (self.run.root / "http").rglob("*") if p.is_file())
        self.assertNotIn(password, contents)
        self.assertNotIn("PRIVATE" + " KEY-----", contents)
        body = (self.run.root / "http/seed/02-11-22-33-44-55/user-data").read_text().split("\n", 1)[1]
        seed = json.loads(body)["autoinstall"]
        self.assertIn("early-commands", seed)
        self.assertNotIn("storage", seed)
        self.assertIn("while [ ! -f /run/shuttle-installer/approved ]", contents)

    def test_grub_and_ipxe_have_their_own_datasource_quoting(self):
        render(self.run)
        ipxe = (self.run.root / "http/boot.ipxe").read_text()
        grub_config = self.run.root / "tftp/grub/grub.cfg"
        grub = grub_config.read_text()
        self.assertIn(" ds=nocloud-net;s=http", ipxe)
        self.assertNotIn("nocloud-net\\;", ipxe)
        self.assertIn("'ds=nocloud-net;s=http", grub)
        self.assertIn("/seed/02-11-22-33-44-55/'", grub)
        self.assertEqual(grub_config.stat().st_mode & 0o777, 0o644)
        self.assertEqual((self.run.root / "tftp").stat().st_mode & 0o777, 0o700)

    def test_generated_shell_and_dnsmasq_syntax(self):
        render(self.run)
        for path in (self.run.root / "network-up.sh", self.run.root / "network-down.sh", self.run.root / "http/scripts/early.sh"):
            subprocess.run(["bash", "-n", str(path)], check=True, capture_output=True)
        self.assertIsNotNone(shutil.which("dnsmasq"), "Install dnsmasq-base to validate the generated DHCP config")
        result = subprocess.run(["dnsmasq", "--test", "--conf-file=" + str(self.run.root / "dnsmasq.conf")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_network_plan_is_scoped_and_does_not_reset_other_state(self):
        render(self.run)
        up = (self.run.root / "network-up.sh").read_text()
        down = (self.run.root / "network-down.sh").read_text()
        self.assertIn("--isolated-link-confirmed", up)
        self.assertIn("ipv4.never-default yes", up)
        carrier = (self.run.root / "carrier.conf").read_text().splitlines()
        self.assertEqual(carrier[1:], [f"match-device=interface-name:{self.config['pxe_interface']}", "ignore-carrier=yes"])
        self.assertIn('ln -T -- "$staged" "$1"', up)
        self.assertLess(up.index("sudo nmcli general reload conf"), up.index("sudo nmcli --wait 20 connection up"))
        self.assertIn('"$target"', down)
        self.assertIn('--comment "$owned"', down)
        self.assertIn('sudo cmp -s "$root/carrier.conf" "$carrier_config"', down)
        self.assertIn('sudo unlink "$carrier_config"', down)
        self.assertLess(down.index('sudo unlink "$carrier_config"'), down.index("sudo nmcli general reload conf"))
        self.assertNotIn("iptables -F", down)
        self.assertNotIn("ufw reset", down)
        self.assertNotIn("sysctl -w", up + down)

    def test_resume_rejects_changed_configuration(self):
        changed = {**self.config, "username": "someoneelse"}
        with self.assertRaises(SetupError):
            Run(self.run.root, changed)

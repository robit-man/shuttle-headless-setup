# Sources and provenance

The physical history is summarized from the operator's local installation notes,
the recovered keyboard/bootstrap conversation, and recorded checks dated
October 16–20, 2026. Those private originals are not
copied into this public repository. No moved/live machine was contacted for
this publication task.

## Primary references

- [Shuttle XH410G specifications](https://www.shuttle.eu/en/products/slim/xh410g/spec) document the PXE-capable NIC, graphics and storage slots.
- [Shuttle XH410G manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH410G/Manual/USER_MANUAL.PDF) documents the firmware menus and the setup and save keys.
- [Shuttle XH510G2 specification and board layout](https://www.shuttle.eu/fileadmin/resources/download/spec/slim/XH510G2_e.pdf): CPU/graphics dependence, M.2 protocols, PCIe and chassis details.
- [Shuttle XH510G2 manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH510G2/Manual/USER_MANUAL.PDF): firmware menus and Save & Exit. Check the actual revision before navigation.
- [Shuttle BIOS FAQ](https://faq.shuttle.eu/faq%3Ahardware%3Abios): model-dependent boot-menu keys.
- [Intel processor suffixes](https://www.intel.com/content/www/us/en/support/articles/000058567/processors/intel-core-processors.html): F-family graphics distinction.
- [Ubuntu 24.04 release directory](https://releases.ubuntu.com/24.04/): official ISO/checksum/signature downloads. The example pins the historically used 24.04.5 filename; verify availability and support before a new run.
- [Ubuntu image verification](https://ubuntu.com/tutorials/how-to-verify-ubuntu): signing-key fingerprints and signed checksum validation.
- [Ubuntu amd64 netboot guide](https://ubuntu.com/server/docs/how-to/installation/how-to-netboot-the-server-installer-on-amd64/): network installer flow.
- [Canonical autoinstall reference](https://canonical-subiquity.readthedocs-hosted.com/en/latest/reference/autoinstall-reference.html): early-command pause/re-read, SSH, source and storage configuration.
- [Canonical autoinstall validation](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/autoinstall-validation.html): configuration validation.
- [Canonical Subiquity source](https://github.com/canonical/subiquity): hash-pinned schema used by `tools/check.py`.
- [Canonical iPXE example](https://github.com/canonical/ubuntu-autoinstall-ipxe): iPXE kernel/datasource argument conventions.
- [iPXE chainloading](https://ipxe.org/howto/chainloading): boot chain and loop avoidance.
- [Cloudflared Quick Tunnel Tray — headless Debian/Ubuntu install](https://github.com/robit-man/cloudflared-quick-tunnel-tray#headless-install-on-debian-or-ubuntu): required post-install Relay access and produced key. The headless procedure and per-user Relay status were reviewed at upstream commit `e8c0bb80191cda481e16548ba9eba06c993077ac`; agents should read the current canonical headless instructions before installing.

The example ISO is chosen for continuity with the recorded installation, not a
claim that this point release should remain current forever. Before changing
its version, verify the new official assets and schema and repeat configuration
and actual boot tests. Do not silently substitute an unrelated release.

Vendor documentation can change. A contradiction with the actual board, CPU,
packet capture or inventory requires investigation, not forced compliance with
the historical case.

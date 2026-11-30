# Hardware and firmware facts

## Video is a CPU capability

The reference box used an Intel Core i3-10105F. Its motherboard HDMI and
DisplayPort produced no video. Intel's F suffix identifies desktop processors
without processor graphics; board video connectors do not create a GPU.

Check the exact installed CPU before replacing cables, waiting for a BIOS
screen, or promising that another motherboard video port will work. A suitable
discrete GPU or a processor with supported integrated graphics can provide a
temporary firmware console. Plan PCIe slot use: a storage adapter may occupy the
slot needed for that temporary GPU. This package does not change processors or
flash firmware automatically. [Intel suffix reference](https://www.intel.com/content/www/us/en/support/articles/000058567/processors/intel-core-processors.html)

## Two M.2 sockets do not mean two NVMe sockets

The XH410G has one M.2 SSD socket that supports SATA or PCIe/NVMe, one
M.2-2230 wireless slot, and a separate 2.5-inch SATA bay. Its firmware manual
lists **M.2 PCIe/SATA Select** under **OnBoard Device Configuration**. If an
installed M.2 drive is missing, check its protocol and the selected firmware
mode for the socket. [Shuttle XH410G specifications](https://www.shuttle.eu/en/products/slim/xh410g/spec)

Shuttle's XH510G2 specification lists two M.2-2280 SSD sockets, both SATA-capable,
with NVMe/PCIe supported by only one. On the tested board, the underside socket
was SATA-only. It is **a separate M.2 socket**, not the 2.5-inch SATA bay.

A Samsung 980 NVMe fitted there mechanically but Linux saw only one NVMe
controller and drive. A PCIe-to-M.2 NVMe adapter made the second drive visible.
The recorded adapter link negotiated PCIe 3.0 x4. A SATA M.2 adapter/enclosure
cannot turn a SATA-only connection into NVMe.

For a new revision, check the markings, board manual and slot protocol instead
of assuming this location rule applies to every Shuttle. Match the adapter to
NVMe, physical slot clearance, available lanes and power. A single-drive passive
adapter does not imply support for multiple NVMe drives or PCIe bifurcation.
[Shuttle specification, storage/board layout](https://www.shuttle.eu/fileadmin/resources/download/spec/slim/XH510G2_e.pdf)

After installing an adapter, power up and inventory again. In the reference
machine the Linux NVMe indices swapped. No SOP may treat `nvme0n1` as a durable
identity. Use short serial for operator identification, measured udev `ID_SERIAL`
for installer matching, and filesystem UUID in fstab.

## Firmware prerequisites

The XH410G has PXE-capable onboard Ethernet. Its firmware manual lists **Delete**
to enter Setup, **OnBoard LAN Function** and **Onboard LAN Boot ROM** in
**Advanced → OnBoard Device Configuration**, and **F4** to save and exit. Use
[runbook 00](runbooks/00-keyboard-only-bootstrap.md) for the operator steps.
[Shuttle XH410G manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH410G/Manual/USER_MANUAL.PDF)

The XH510G2 reference firmware exposed:

- **Delete**: BIOS setup.
- **Advanced → Onboard Device Configuration**: `Onboard i219 Function` and
  `Onboard LAN Boot ROM`, both enabled for the network boot path.
- UEFI IPv4 network boot and a suitable boot priority/one-time selection.
- **F4**: Save & Exit in the referenced manual.

F7, and on some models F11/Escape, are documented boot-menu keys. The original
F7/F11 trials failed to produce network traffic. The conversation's successful
keyboard-only sequence has now been recovered in
[runbook 00](runbooks/00-keyboard-only-bootstrap.md): timed Delete, Right,
Down/Enter navigation, `+`, F4/Enter, then a measured wait. It is tied to the
reference layout and disabled LAN Boot ROM assumption, not a universal BIOS
navigation sequence. That runbook also covers the server corrections and single
Ctrl+Alt+Delete retry that brought up the live installer.

Use a console if firmware state cannot be established safely. PXE is not a BMC:
a cable and DHCP server cannot enable a disabled boot ROM on a blank machine.
[Shuttle manual](https://download.shuttle.com/MiniPC%26AIO/slim/XH510G2/Manual/USER_MANUAL.PDF),
[boot-menu FAQ](https://faq.shuttle.eu/faq%3Ahardware%3Abios)

## What observations actually establish

| Observation | Establishes | Does not establish |
| --- | --- | --- |
| Solid/flashing Ethernet LEDs | Physical link/activity | PXE execution or correct MAC |
| Caps Lock toggles | Keyboard response | BIOS menu state or successful boot selection |
| DHCP with client architecture | Firmware reached network boot | TFTP/HTTP transfer success |
| TFTP shim and GRUB requests | Boot chain advanced | Installer running or disk install complete |
| Kernel/initrd/ISO and seed GETs | Installer assets requested | Safe disk selection |
| Paused inventory plus pinned SSH | Live inspection available | Installed-system identity |
| Verified password SSH and expected SSD root | Installed login works | Boot priority after every future firmware change |

Shuttle advertises Wake-on-LAN and power-after-failure options, but they were
not qualified by the recorded setup. Do not present them as tested recovery
features. A serial-port accessory is not automatically a firmware serial console.

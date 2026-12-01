# 01 — Discovery before changing anything

When the owner needs keyboard input to make the Shuttle reachable on Ethernet,
start with [runbook 00](00-keyboard-only-bootstrap.md) and return here after the
first keyboard attempt.

## Existing OS first

If the box already boots and has a usable login, find its address through the
router's leases or existing inventory and recover that OS. Read runbook 05 for
password SSH. A blank-screen F-series CPU can still run a healthy headless OS.
Reinstallation is not a general SSH repair technique.

## Workstation and link inventory

```bash
ip -br link
ip -br -4 address
ip -4 route
ip -4 route get 1.1.1.1
nmcli device status
```

Identify the Wi-Fi/uplink and the dedicated wired interface. Never copy the
historical interface names into another workstation. Connect the Shuttle
directly to the dedicated Ethernet adapter, not through the router/switch.
Check link without disconnecting Internet:

```bash
cat /sys/class/net/ACTUAL_PXE_NIC/carrier
ip -s link show dev ACTUAL_PXE_NIC
sudo timeout 45 tcpdump -ni ACTUAL_PXE_NIC -c 100 -e 'arp or (udp port 67 or 68)'
```

For a USB Ethernet adapter, check `lsusb`, `ip -br link`, and
`sudo journalctl -k --since '2 minutes ago'` after inserting it. If the kernel
reports `unable to enumerate USB device` or `error -71`, try an alternate
rear data port on the workstation and check again. Continue when Linux lists
the new Ethernet interface and reports carrier. The verified XH410G run used a
Realtek USB Ethernet adapter that initialized after moving to a rear port.

If the dedicated interface is administratively down, bring only that interface
up (`sudo ip link set dev ACTUAL_PXE_NIC up`) before capturing. This does not
assign an IP/gateway or justify changing the uplink. A hardware label can seed
the expected MAC when PXE is not yet enabled; confirm it against actual packets.

Read Ethernet source addresses and DHCP `chaddr`/client architecture. The
reference run initially had a mistyped MAC; matching the wrong MAC caused the
known-client DHCP policy to ignore the real box. Measure it from traffic and
check it against the hardware label or the MAC the owner already supplied.
Convert a 12-digit label to six colon-separated pairs for `site.json`. The
sample `02:11:22:33:44:55` is fictitious.

If no boot traffic arrives, validate the server-side interface/cable and move to
the firmware decision tree. Do not repeatedly ask the owner to reboot while
the server is unprepared or no boot condition has changed.

## Fill the configuration

Copy `examples/site.json` to ignored `site.json`, then set interfaces, MAC,
subnet/server/target addresses, DNS, username, hostname and release. The example
uses a dedicated `192.168.77.0/24` segment and port 8089. Pick another private
subnet if it overlaps a workstation LAN, VPN or container network.

```bash
./shuttle doctor
./shuttle init
```

`init` generates a new random operator password and a separate temporary live
installer key. It refuses a nonempty run directory rather than replacing access
mid-installation. No existing SSH key is exported.

## Verification

Record the physical cable, actual NICs, observed MAC and untouched uplink route
in private run notes. Doctor must pass. Missing tools, wrong interfaces, route
overlap or an unexpected default route are blockers to network startup, not
reasons to disable checks.

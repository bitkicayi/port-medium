import os
import tempfile
import unittest

from port_medium import ports
from tests.helpers import fake_root


class Scan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = fake_root(self.tmp.name)
        self.ports = ports.scan(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_placeholders_and_virtual_ttys_are_skipped(self):
        self.assertEqual([p.name for p in self.ports], ["ttyACM0", "ttyUSB0", "ttyS0", "ttyS10"])

    def test_cp2102(self):
        p = {p.name: p for p in self.ports}["ttyUSB0"]
        self.assertEqual((p.vid, p.pid, p.serial, p.location, p.interface), ("10c4", "ea60", "0001", "1-1.2", 0))
        self.assertEqual((p.kind, p.driver, p.chip, p.native), ("usb", "cp210x", "cp2102", False))
        self.assertIn("/dev/esp-cam", p.links)
        self.assertIn("/dev/serial/by-id/usb-Silicon_Labs_CP2102-if00-port0", p.links)
        self.assertNotIn("/dev/stdin", p.links)

    def test_native_acm(self):
        p = {p.name: p for p in self.ports}["ttyACM0"]
        self.assertEqual((p.driver, p.native, p.location), ("cdc_acm", True, "1-4"))

    def test_builtin_uart(self):
        p = {p.name: p for p in self.ports}["ttyS0"]
        self.assertEqual((p.kind, p.vid), ("uart", None))

    def test_weak_serial_identity_uses_location(self):
        p = {p.name: p for p in self.ports}["ttyUSB0"]
        self.assertIn("1-1.2", p.identity)
        q = {p.name: p for p in self.ports}["ttyACM0"]
        self.assertIn("F4:12:FA:43:B1:08", q.identity)

    def test_builtin_uarts_are_not_each_other(self):
        a, b = [p for p in self.ports if p.kind == "uart"]
        self.assertNotEqual(a.identity, b.identity)

    def test_resolve(self):
        r = lambda a: ports.resolve(a, self.ports, self.root).name  # noqa: E731
        self.assertEqual(r("ttyUSB0"), "ttyUSB0")
        self.assertEqual(r("USB0"), "ttyUSB0")
        self.assertEqual(r("/dev/ttyACM0"), "ttyACM0")
        self.assertEqual(r("esp-cam"), "ttyUSB0")
        self.assertEqual(r("/dev/serial/by-id/usb-Silicon_Labs_CP2102-if00-port0"), "ttyUSB0")
        with self.assertRaises(ports.NotFound):
            r("ttyUSB9")
        with self.assertRaises(ports.Ambiguous):
            ports.resolve(None, self.ports, self.root)
        self.assertEqual(ports.resolve(None, self.ports[:1]).name, "ttyACM0")
        with self.assertRaises(ports.NotFound):
            ports.resolve(None, [])

    def test_exotic_devices(self):
        m, s = os.openpty()
        link = os.path.join(self.root, "vmodem")
        try:
            os.symlink(os.ttyname(s), link)
            p = ports.resolve("/vmodem", self.ports, self.root)
            self.assertEqual((p.kind, p.dev), ("other", "/vmodem"))
            self.assertIsNone(ports.again(p, root=self.root))             # a leftover link proves nothing
            self.assertIsNotNone(ports.again(p, left=False, root=self.root))
            os.symlink(os.ttyname(s), link + ".new")
            os.replace(link + ".new", link)                               # socat came back and made its own
            self.assertIsNotNone(ports.again(p, root=self.root))
            os.unlink(link)
            self.assertIsNone(ports.again(p, root=self.root))
        finally:
            os.close(m)
            os.close(s)
        self.assertNotIn("mark", self.ports[0].as_json())

    def test_natural_sort(self):
        self.assertEqual(sorted(["ttyUSB10", "ttyUSB2"], key=ports.natural_key), ["ttyUSB2", "ttyUSB10"])

    def test_no_sys(self):
        self.assertEqual(ports.scan(self.root + "/nowhere"), [])


class UdevProps(unittest.TestCase):
    def test_parse(self):
        import subprocess

        def run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, "ID_VENDOR_ID=10c4\nID_PATH=pci-0000:00:14.0-usb-0:1.2:1.0\n", "")
        self.assertEqual(ports.udev_props("/dev/ttyUSB0", run)["ID_VENDOR_ID"], "10c4")

    def test_failure_is_empty(self):
        def run(cmd, **kw):
            raise FileNotFoundError
        self.assertEqual(ports.udev_props("/dev/x", run), {})

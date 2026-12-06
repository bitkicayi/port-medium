import os
import tempfile
import unittest

from port_medium import names
from port_medium.ports import Port

PROPS = {"ID_VENDOR_ID": "10c4", "ID_MODEL_ID": "ea60", "ID_SERIAL_SHORT": "02A1B2C3",
         "ID_PATH": "pci-0000:00:14.0-usb-0:1.2:1.0", "ID_USB_INTERFACE_NUM": "00"}


def port(serial="02A1B2C3"):
    return Port("ttyUSB0", "/dev/ttyUSB0", "usb", "cp210x", "10c4", "ea60", "Silicon Labs", "CP2102", serial, "1-1.2", 0)


class Rule(unittest.TestCase):
    def test_by_serial(self):
        r = names.make_rule(port(), PROPS, "esp-cam")
        self.assertIn('ENV{ID_SERIAL_SHORT}=="02A1B2C3"', r.line)
        self.assertNotIn("ID_PATH", r.line)
        self.assertIn('SYMLINK+="esp-cam"', r.line)
        self.assertIn('ENV{ID_MM_DEVICE_IGNORE}="1"', r.line)
        self.assertIn('ENV{ID_USB_INTERFACE_NUM}=="00"', r.line)
        self.assertFalse(r.by_socket)

    def test_weak_serial_goes_to_socket(self):
        props = dict(PROPS, ID_SERIAL_SHORT="0001")
        r = names.make_rule(port("0001"), props, "x")
        self.assertIn('ENV{ID_PATH}=="pci-0000:00:14.0-usb-0:1.2:1.0"', r.line)
        self.assertTrue(r.by_socket)

    def test_no_serial_no_path(self):
        props = {"ID_VENDOR_ID": "1a86", "ID_MODEL_ID": "7523"}
        with self.assertRaises(names.NoAnchor):
            names.make_rule(port(None), props, "x")

    def test_quotes_in_serial_never_reach_the_rule(self):
        props = dict(PROPS, ID_SERIAL_SHORT='a"b')
        r = names.make_rule(port('a"b'), props, "x")
        self.assertNotIn('a"b', r.line)
        self.assertTrue(r.by_socket)


class Alias(unittest.TestCase):
    def test_format(self):
        for bad in ("", "-x", "a b", "a/b", "ttyFOO", 'x"y', "x" * 70):
            with self.assertRaises(names.BadAlias, msg=bad):
                names.check_alias(bad, "/nonexistent")
        names.check_alias("esp-cam_2.0", "/nonexistent")

    def test_taken(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "dev"))
            open(os.path.join(t, "dev/sda"), "w").close()
            with self.assertRaises(names.BadAlias):
                names.check_alias("sda", t)
            os.symlink("ttyUSB0", os.path.join(t, "dev/mine"))
            names.check_alias("mine", t, {"mine": ("", "")})      # ours: renaming it is fine


class File(unittest.TestCase):
    def test_roundtrip_and_replace(self):
        e = names.with_rule({}, names.make_rule(port(), PROPS, "a"), port())
        e = names.with_rule(e, names.make_rule(port(), PROPS, "b"), port())
        text = names.render(e)
        back = names.parse(text)
        self.assertEqual(list(back), ["a", "b"])
        self.assertTrue(back["a"][0].startswith("# port-medium: a = Silicon Labs CP2102"))
        self.assertEqual(names.parse(names.render(back)), back)
        e2 = names.with_rule(back, names.make_rule(port(), dict(PROPS, ID_SERIAL_SHORT="FFEE11"), "a"), port())
        self.assertIn("FFEE11", names.parse(names.render(e2))["a"][1])
        self.assertEqual(len(names.parse(names.render(e2))), 2)

    def test_write_uses_tee_then_reloads(self):
        calls = []

        class R:
            returncode = 0

        def run(cmd, **kw):
            calls.append((cmd, kw.get("input")))
            return R()
        self.assertTrue(names.write("X", "/tmp/rules", run))
        self.assertEqual(calls[0][0][-2:], ["tee", "/tmp/rules"])
        self.assertEqual(calls[0][1], "X")
        self.assertIn("--reload-rules", calls[1][0])
        self.assertIn("trigger", calls[2][0])

    def test_missing_file(self):
        self.assertEqual(names.read("/nonexistent/x.rules"), {})

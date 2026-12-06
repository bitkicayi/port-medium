import unittest
from types import SimpleNamespace as NS

from port_medium import doctor

# plain namespaces: building grp/pwd struct sequences by hand upsets python 3.10 at exit
G = NS(gr_name="dialout", gr_gid=20, gr_mem=["ege"])
G2 = NS(gr_name="dialout", gr_gid=20, gr_mem=[])
PW = NS(pw_name="ege", pw_uid=1000, pw_gid=1000)


class Dialout(unittest.TestCase):
    def check(self, groups, g=G, uid=1000):
        return doctor.check_dialout(uid=uid, groups=groups, getgr=lambda n: g, getpw=lambda u: PW)[:2]

    def test_ok(self):
        self.assertEqual(self.check([1000, 20]), ("ok", "dr_dialout_ok"))

    def test_member_but_session_is_older(self):
        self.assertEqual(self.check([1000]), ("warn", "dr_dialout_relog"))

    def test_not_member(self):
        self.assertEqual(self.check([1000], G2), ("bad", "dr_dialout_missing"))

    def test_root(self):
        self.assertEqual(self.check([], uid=0), ("ok", "dr_root"))

    def test_no_group(self):
        def nope(n):
            raise KeyError(n)
        self.assertEqual(doctor.check_dialout(uid=1000, groups=[], getgr=nope, getpw=lambda u: PW)[1],
                         "dr_no_dialout_group")


class Kernel(unittest.TestCase):
    LOG = [
        "usb 1-1.3: new full-speed USB device number 7 using xhci_hcd",
        "usb 1-1.3: usbfs: interface 0 claimed by ch341 while 'brltty' sets config #1",
        "ch341-uart ttyUSB1: ch341-uart converter now disconnected from ttyUSB1",
        "usb 1-2: device descriptor read/64, error -71",
        "cp210x converter now attached to ttyUSB0",
        "input: Logitech keyboard",
    ]

    def test_reads_trouble_and_events(self):
        events, f = doctor.read_kernel(self.LOG)
        keys = {k for _lv, k, _kw in f}
        self.assertEqual(keys, {"dr_k_brltty", "dr_k_enum"})
        self.assertNotIn("input: Logitech keyboard", events)
        self.assertEqual(events[-1], "cp210x converter now attached to ttyUSB0")

    def test_quiet_log(self):
        self.assertEqual(doctor.read_kernel(["input: Logitech keyboard"]), ([], []))

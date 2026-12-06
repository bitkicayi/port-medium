import os
import tempfile
import unittest

from port_medium import holders
from port_medium.holders import Holder


class Find(unittest.TestCase):
    def test_fake_proc(self):
        with tempfile.TemporaryDirectory() as t:
            def proc(pid, comm, cmd, fds):
                b = os.path.join(t, "proc", str(pid))
                os.makedirs(os.path.join(b, "fd"))
                open(os.path.join(b, "comm"), "w").write(comm + "\n")
                open(os.path.join(b, "cmdline"), "wb").write(cmd.replace(" ", "\0").encode())
                for i, target in enumerate(fds):
                    os.symlink(target, os.path.join(b, "fd", str(i)))
            proc(100, "screen", "screen /dev/ttyUSB0 115200", ["/dev/pts/1", "/dev/ttyUSB0"])
            proc(101, "bash", "bash", ["/dev/pts/1"])
            proc(102, "python3", "python3 -m platformio device monitor", ["/dev/ttyUSB1"])
            hs = holders.find("/dev/ttyUSB0", t)
            self.assertEqual([(h.pid, h.comm, h.sure) for h in hs], [(100, "screen", True)])
            self.assertEqual(holders.find("/dev/ttyUSB1", t)[0].pid, 102)


class Hints(unittest.TestCase):
    def k(self, comm, cmd=""):
        return holders.hint_key(Holder(1, comm, cmd, True))

    def test_hints(self):
        self.assertEqual(self.k("ModemManager"), "hint_mm")
        self.assertEqual(self.k("brltty"), "hint_brltty")
        self.assertEqual(self.k("screen"), "hint_screen")
        self.assertEqual(self.k("picocom"), "hint_term")
        self.assertEqual(self.k("python3", "python3 /usr/bin/pio device monitor"), "hint_pio")
        self.assertEqual(self.k("python3", "python3 idf.py monitor"), "hint_pio")
        self.assertEqual(self.k("python3", "python3 esptool.py write_flash"), "hint_esptool")
        self.assertEqual(self.k("python3", "python3 odrivetool"), "hint_odrive")
        self.assertEqual(self.k("serial-monitor"), "hint_arduino")
        self.assertEqual(self.k("mystery"), "hint_other")

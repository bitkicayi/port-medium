import argparse
import contextlib
import io
import os
import tempfile
import unittest

from port_medium import cli, holders, i18n, serialio
from port_medium.holders import Flasher
from port_medium.ports import Port


class FakeSerial:
    def __init__(self, n, unplug_at):
        self.n, self.unplug_at, self.resets, self.reads, self.closed = n, unplug_at, 0, 0, False
        self.chatty = b""

    def set_baud(self, b):
        pass

    def reset(self):
        self.resets += 1

    def read(self, timeout):
        assert not self.closed, "read after close"
        self.reads += 1
        if self.n == 0 and self.reads == self.unplug_at:
            raise serialio.Gone("/dev/ttyACM0")
        return b""

    def read_for(self, seconds):
        return self.chatty

    def write(self, data):
        pass

    def close(self):
        self.closed = True


class Desk:
    """One board. It can be unplugged once (unplug_at = which read), or flashed (flash_looks = how many
    looks at /proc see the flasher)."""
    demo = False
    root = "/"
    listen_limit = 0.5

    def __init__(self, unplug_at=None, flash_looks=0):
        self.port = Port("ttyACM0", "/dev/ttyACM0", "usb", "cdc_acm", "1a86", "55d3", None, "USB Single Serial",
                         "5C37274684", "1-2", 0, chip="ch343")
        self.opened, self.exclusive = [], []
        self.unplug_at, self.flash_looks = unplug_at, flash_looks

    def ports(self):
        return [self.port]

    def holders(self, port):
        return []

    def flashers(self, port):
        if self.flash_looks:
            self.flash_looks -= 1
            return [Flasher(4321, "python3", "python3 /home/you/.platformio/packages/tool-esptoolpy/esptool.py "
                                             "--port /dev/ttyACM0 write_flash 0x10000 firmware.bin")]
        return []

    def open(self, port, baud=115200, exclusive=True):
        s = FakeSerial(len(self.opened), self.unplug_at)
        self.opened.append(s)
        self.exclusive.append(exclusive)
        return s

    def sleep(self, s):
        pass


def listen(desk=None, **kw):
    a = argparse.Namespace(port="ttyACM0", baud=115200, reset=False, time=False, hex=False, log=None,
                           follow=True, eol="lf", no_input=True)
    vars(a).update(kw)
    desk = desk or Desk(unplug_at=2)
    err = io.StringIO()
    i18n.set_lang("en")
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        rc = cli.cmd_listen(a, desk)
    return rc, desk, err.getvalue()


class Follow(unittest.TestCase):
    def test_reset_again_on_return(self):
        rc, desk, err = listen(reset=True)
        self.assertEqual(rc, 0)
        self.assertEqual(len(desk.opened), 2)
        self.assertEqual([s.resets for s in desk.opened], [1, 1])
        self.assertIn("it's back, as ttyACM0", err)
        self.assertIn("rebooting it once more", err)

    def test_no_reset_means_no_reset(self):
        rc, desk, err = listen()
        self.assertEqual([s.resets for s in desk.opened], [0, 0])
        self.assertNotIn("rebooting", err)

    def test_without_follow_it_just_leaves(self):
        rc, desk, err = listen(follow=False, reset=True)
        self.assertEqual(rc, cli.EXIT_NOPORT)
        self.assertEqual(len(desk.opened), 1)

    def test_lock_only_when_not_following(self):
        self.assertEqual(listen(follow=False)[1].exclusive, [True])
        self.assertEqual(set(listen()[1].exclusive), {False})


class StepAside(unittest.TestCase):
    def test_steps_aside_and_comes_back(self):
        rc, desk, err = listen(Desk(flash_looks=3))
        self.assertEqual(rc, 0)
        self.assertEqual(len(desk.opened), 2)
        self.assertTrue(desk.opened[0].closed)
        self.assertIn("esptool.py (pid 4321) wants ttyACM0. stepping aside", err)
        self.assertIn("the flasher is done", err)
        self.assertIn("it's back, as ttyACM0", err)
        self.assertIn("--reset shows its boot log", err)
        self.assertEqual(desk.exclusive, [False, False])

    def test_reset_after_flash(self):
        rc, desk, err = listen(Desk(flash_looks=2), reset=True)
        self.assertEqual(desk.opened[1].resets, 1)
        self.assertIn("rebooting it once more", err)
        self.assertNotIn("--reset shows", err)

    def test_no_second_reboot_if_it_is_already_talking(self):
        desk = Desk(flash_looks=2)
        orig = desk.open

        def open_(port, baud=115200, exclusive=True):
            s = orig(port, baud, exclusive)
            s.chatty = b"ESP-ROM:esp32s3-20210327\r\n"     # the flasher's own hard reset, caught live
            return s
        desk.open = open_
        rc, desk, err = listen(desk, reset=True)
        self.assertEqual(desk.opened[1].resets, 0)
        self.assertNotIn("rebooting it once more", err)

    def test_without_follow_it_does_not_look(self):
        rc, desk, err = listen(Desk(flash_looks=5), follow=False)
        self.assertEqual(len(desk.opened), 1)
        self.assertEqual(desk.flash_looks, 5)


class SpotsFlashers(unittest.TestCase):
    YES = [
        "python3 -m esptool --chip esp32s3 -p /dev/ttyACM0 write_flash 0x0 fw.bin",
        "/usr/bin/python3 /home/you/.platformio/penv/bin/pio run -t upload",
        "/home/you/.platformio/penv/bin/python /home/you/.platformio/penv/bin/platformio run --target upload",
        "python /home/you/esp/esp-idf/tools/idf.py -p /dev/ttyACM0 flash monitor",
        "/usr/bin/avrdude -C avrdude.conf -p atmega328p -c arduino -P /dev/ttyUSB0 -b 115200 -U flash:w:x.hex",
        "/opt/arduino-cli upload -p /dev/ttyUSB0 --fqbn arduino:avr:nano",
        "stm32flash -w fw.bin /dev/ttyUSB0",
    ]
    NO = [
        "/usr/bin/python3 /home/you/.platformio/penv/bin/pio device monitor",
        "/usr/bin/python3 /home/you/.platformio/penv/bin/pio run",
        "python idf.py build",
        "python idf.py monitor",
        "arduino-cli daemon --port 50051",
        "screen /dev/ttyACM0 115200",
        "vim esptool-notes.md",
        "bash",
    ]

    def test_is_flasher(self):
        for c in self.YES:
            self.assertTrue(holders._is_flasher(c), c)
        for c in self.NO:
            self.assertFalse(holders._is_flasher(c), c)

    def test_which_port(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "dev"))
            for n in ("ttyACM0", "ttyUSB0"):
                open(os.path.join(t, "dev", n), "w").close()
            os.symlink("ttyACM0", os.path.join(t, "dev/s3"))

            def proc(pid, cmd):
                b = os.path.join(t, "proc", str(pid))
                os.makedirs(b)
                open(os.path.join(b, "cmdline"), "wb").write(cmd.replace(" ", "\0").encode() + b"\0")
                open(os.path.join(b, "comm"), "w").write(cmd.split()[0][:15] + "\n")
            proc(10, "python3 -m esptool -p /dev/ttyUSB0 write_flash 0 a.bin")     # another board
            proc(11, "python3 -m esptool -p /dev/s3 write_flash 0 b.bin")          # ours, by its alias
            proc(12, "/usr/bin/pio run -t upload")                                 # auto-detect: maybe ours
            proc(13, "screen /dev/ttyACM0")                                        # not a flasher
            acm = Port("ttyACM0", "/dev/ttyACM0", "usb")
            self.assertEqual([f.pid for f in holders.flashers(acm, t)], [11, 12])
            usb = Port("ttyUSB0", "/dev/ttyUSB0", "usb")
            self.assertEqual([f.pid for f in holders.flashers(usb, t)], [10, 12])

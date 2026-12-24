import os
import unittest

from port_medium import serialio


class Pty(unittest.TestCase):
    def setUp(self):
        self.m, self.s = os.openpty()
        self.name = os.ttyname(self.s)

    def tearDown(self):
        for fd in (self.m, self.s):
            try:
                os.close(fd)
            except OSError:
                pass

    def test_roundtrip_and_odd_baud(self):
        with serialio.Serial(self.name, 74880) as ser:     # esp8266 boot rate, termios2 territory
            self.assertEqual(ser.baud, 74880)
            os.write(self.m, b"ets Jan  8 2013,rst cause:2\r\n")
            self.assertIn(b"rst cause:2", ser.read_for(0.3))
            ser.write(b"AT\r\n")
            self.assertIn(b"AT\r\n", os.read(self.m, 64))
            ser.reset()                                    # ptys have no modem lines; must not explode

    def test_gone(self):
        ser = serialio.Serial(self.name)
        os.close(self.m)
        with self.assertRaises(serialio.Gone):
            for _ in range(10):
                ser.read(0.2)
        ser.close()

    def test_not_a_serial_port(self):
        for exclusive in (True, False):
            with self.assertRaises(OSError):              # termios.error isn't one
                serialio.Serial("/dev/null", exclusive=exclusive)

    def test_exclusive_released_on_close(self):
        serialio.Serial(self.name).close()
        serialio.Serial(self.name).close()                # would be EBUSY if TIOCEXCL stuck around

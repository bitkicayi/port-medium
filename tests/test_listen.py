import contextlib
import io
import os
import threading
import unittest

from port_medium import cli, serialio
from tests.helpers import run_cli
from tests.test_follow import Desk, listen


class Typed(unittest.TestCase):
    def setUp(self):
        self.r, self.w = os.pipe()
        self.typed = cli.Typed(self.r)

    def tearDown(self):
        os.close(self.r)
        if self.w is not None:
            os.close(self.w)

    def hang_up(self):
        os.close(self.w)
        self.w = None

    def test_a_burst_through_a_pipe_that_stays_open(self):
        os.write(self.w, b"one\r\ntwo\n\nthr")
        self.assertEqual([self.typed.line() for _ in range(4)], [b"one", b"two", b"", None])
        os.write(self.w, b"ee\n")
        self.assertEqual(self.typed.line(), b"three")
        self.assertIsNone(self.typed.line())

    def test_last_line_without_a_newline(self):
        os.write(self.w, b"one\ntwo")
        self.hang_up()
        got = [self.typed.line() for _ in range(5)]
        self.assertEqual([x for x in got if x is not None], [b"one", b"two"])
        self.assertFalse(self.typed.open)


class ExitCodes(unittest.TestCase):
    def refuse(self, error):
        desk = Desk()

        def open_(port, baud=115200, exclusive=True):
            raise error
        desk.open = open_
        with self.assertRaises(SystemExit) as e:
            listen(desk)
        return e.exception.code

    def test_only_busy_is_busy(self):
        self.assertEqual(self.refuse(serialio.Busy("/dev/ttyACM0")), cli.EXIT_BUSY)
        self.assertEqual(self.refuse(PermissionError(13, "Permission denied")), cli.EXIT_ERR)
        self.assertEqual(self.refuse(OSError(5, "Input/output error")), cli.EXIT_ERR)


class Pty(unittest.TestCase):
    def test_follow_does_not_wait_for_a_dead_pty(self):
        m, s = os.openpty()
        name = os.ttyname(s)
        os.close(s)
        t = threading.Timer(1.0, os.close, (m,))
        t.start()
        r = run_cli("listen", name, "-b", "115200", "--follow", "--no-input")
        t.join()
        self.assertEqual(r.returncode, cli.EXIT_NOPORT)
        self.assertIn("not waiting", r.stderr)


class BadInput(unittest.TestCase):
    def test_log_that_cannot_be_written(self):
        rc, desk, err = listen(Desk(), log="/nonexistent/run.log")
        self.assertEqual(rc, cli.EXIT_ERR)
        self.assertIn("can't write the log to /nonexistent/run.log", err)
        self.assertTrue(desk.opened[0].closed)

    def test_impossible_baud(self):
        for b in ("-5", "0", "4294967296", "fast"):
            with self.subTest(b), contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as e:
                    cli.main(["listen", "ttyUSB0", "--demo", f"--baud={b}"])
                self.assertEqual(e.exception.code, cli.EXIT_USAGE)
                self.assertIn(b, err.getvalue())

    def test_not_a_serial_port(self):
        r = run_cli("listen", "/dev/null", "-b", "9600", "--follow")
        self.assertEqual(r.returncode, cli.EXIT_ERR)
        self.assertNotIn("Traceback", r.stderr)

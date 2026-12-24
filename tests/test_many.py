import contextlib
import io
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from port_medium import cli
from tests.helpers import ROOT, run_cli


class Labelled(unittest.TestCase):
    def printer(self, **kw):
        return cli.Printer(False, kw.get("hexmode", False), None, kw.get("grep"), None, kw.get("label", "a "))

    def said(self, f):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            f()
        return out.getvalue()

    def test_whole_lines_only(self):
        p = self.printer()

        def f():
            p(b"one\r\ntw")
            p(b"o\r\nlogin: ")
            p.tick()
        self.assertEqual(self.said(f), "a one\na two\n")
        p.PAUSE = 0
        self.assertEqual(self.said(p.tick), "a login: \n")               # nothing more is coming; show the prompt

    def test_hex_and_grep(self):
        p = self.printer(hexmode=True)
        self.assertTrue(self.said(lambda: p(b"\x01\x02")).startswith("a 01 02 "))
        p = self.printer(grep=re.compile("w"))
        self.assertEqual(self.said(lambda: p(b"one\ntwo\n")), "a two\n")


class Several(unittest.TestCase):
    def test_demo_desk(self):
        r = run_cli("listen", "ttyUSB0", "selfright", "-b", "115200", "--demo", stdin="hello\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"(?m)^ttyUSB0   angle=")
        self.assertRegex(r.stdout, r"(?m)^selfright roll=")
        self.assertNotIn("who's there", r.stdout)                        # to which one? nobody
        self.assertEqual([ln for ln in r.stdout.splitlines() if not re.match(r"(ttyUSB0  |selfright) ", ln)], [])

    def test_one_board_twice_is_one_board(self):
        r = run_cli("listen", "ttyUSB0", "ball-balancer", "-b", "115200", "--demo", "--no-input")
        self.assertRegex(r.stdout, r"(?m)^angle=")

    def test_a_busy_one_stops_the_show(self):
        self.assertEqual(run_cli("listen", "ttyUSB0", "ttyACM1", "--demo").returncode, cli.EXIT_BUSY)

    def test_one_log_each(self):
        with tempfile.TemporaryDirectory() as t:
            run_cli("listen", "ttyUSB0", "selfright", "-b", "115200", "--demo", "--log", os.path.join(t, "run.log"))
            self.assertEqual(sorted(os.listdir(t)), ["run.selfright.log", "run.ttyUSB0.log"])
            with open(os.path.join(t, "run.selfright.log"), "rb") as f:
                self.assertNotIn(b"angle=", f.read())


class Ptys(unittest.TestCase):
    def setUp(self):
        self.ends = [os.openpty() for _ in range(2)]
        self.names = [os.ttyname(s) for _m, s in self.ends]
        env = dict(os.environ, PYTHONPATH=ROOT, NO_COLOR="1", PM_LANG="en")
        self.p = subprocess.Popen([sys.executable, "-m", "port_medium", "listen", *self.names, "-b", "115200", "--no-input"],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=ROOT)
        time.sleep(1.0)

    def tearDown(self):
        self.p.kill()
        self.p.communicate()
        for pair in self.ends:
            for fd in pair:
                with contextlib.suppress(OSError):
                    os.close(fd)

    def test_nothing_is_lost_or_mixed_up(self):
        def talk(n):
            for i in range(300):
                os.write(self.ends[n][0], f"board{n} line{i}\r\n".encode())
                if i % 20 == 0:
                    time.sleep(0.01)
        writers = [threading.Thread(target=talk, args=(n,)) for n in range(2)]
        for t in writers:
            t.start()
        for t in writers:
            t.join()
        time.sleep(0.6)
        self.p.send_signal(signal.SIGINT)
        out, err = self.p.communicate(timeout=10)
        self.assertEqual(self.p.returncode, 0, err)
        self.assertNotIn("Traceback", err)
        for n in range(2):
            label = os.path.basename(self.names[n])
            mine = [ln.split(None, 1)[1] for ln in out.splitlines() if ln.split()[0] == label]
            self.assertEqual(mine, [f"board{n} line{i}" for i in range(300)])

    def test_the_others_stay_when_one_leaves(self):
        os.close(self.ends[0][1])
        os.close(self.ends[0][0])
        time.sleep(0.5)
        self.assertIsNone(self.p.poll())
        os.write(self.ends[1][0], b"still here\r\n")
        time.sleep(0.4)
        os.close(self.ends[1][1])
        os.close(self.ends[1][0])
        out, err = self.p.communicate(timeout=10)
        self.assertIn("still here", out)
        self.assertEqual(self.p.returncode, cli.EXIT_NOPORT, err)

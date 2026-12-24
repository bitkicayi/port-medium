import argparse
import contextlib
import io
import json
import os
import tempfile
import time
import unittest

from port_medium import cli, i18n
from port_medium.ports import Port
from tests.helpers import run_cli

NANO = Port("ttyUSB1", "/dev/ttyUSB1", "usb", "ch341", "1a86", "7523", location="1-1.3", chip="ch340")
S3 = Port("ttyACM0", "/dev/ttyACM0", "usb", "cdc_acm", "303a", "1001", serial="$(touch pwned); F4:12",
          location="1-1.4", links=["/dev/serial/by-id/x", "/dev/selfright"], chip="esp usb-serial/jtag")


class Desk:
    demo = False

    def __init__(self, *frames, locked=0):
        self.frames, self.locked = list(frames), locked

    def ports(self):
        if not self.frames:
            raise KeyboardInterrupt
        return self.frames.pop(0)

    def can_open(self, port):
        self.locked -= 1
        return self.locked < 0

    def sleep(self, s):
        time.sleep(0.02)


def watch(desk, **kw):
    a = argparse.Namespace(json=False, exec=None)
    vars(a).update(kw)
    i18n.set_lang("en")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.cmd_watch(a, desk)
    return rc, out.getvalue(), err.getvalue()


class Watch(unittest.TestCase):
    def test_json_lines(self):
        rc, out, _err = watch(Desk([NANO], [NANO, S3], [S3]), json=True)
        self.assertEqual(rc, 0)
        ev = [json.loads(ln) for ln in out.splitlines()]
        self.assertEqual([(e["event"], e["name"]) for e in ev],
                         [("present", "ttyUSB1"), ("arrived", "ttyACM0"), ("left", "ttyUSB1")])
        self.assertEqual(ev[1]["usb_id"], "303a:1001")
        self.assertRegex(ev[1]["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4}$")

    def errand(self, desk, cmd='printf "%s|" "$PM_DEV" "$PM_NAME" "$PM_USB_ID" "$PM_SERIAL" >> "$OUT"'):
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, "out")
            os.environ["OUT"] = path
            try:
                _rc, out, err = watch(desk, exec=cmd)
                time.sleep(0.2)
                with contextlib.suppress(FileNotFoundError), open(path) as f:
                    return f.read(), out, err
                return "", out, err
            finally:
                del os.environ["OUT"]

    def test_exec_on_arrival_only(self):
        settle = [[S3]] * 20
        got, out, _err = self.errand(Desk([NANO], [NANO, S3], [NANO, S3], *settle))
        self.assertEqual(got, "/dev/ttyACM0|selfright|303a:1001|$(touch pwned); F4:12|")
        self.assertEqual(out.count("running:"), 1)

    def test_exec_waits_for_permissions(self):
        _got, out, _err = self.errand(Desk([], [S3], [S3], [S3], locked=5))
        self.assertNotIn("running:", out)
        _got, out, _err = self.errand(Desk([], [S3], [S3], [S3], [S3], locked=2))
        self.assertEqual(out.count("running:"), 1)

    def test_exec_skips_a_board_that_left(self):
        self.assertNotIn("running:", self.errand(Desk([], [S3], [], []))[1])

    def test_exec_failure_is_said(self):
        err = self.errand(Desk([], [S3], *[[S3]] * 30), "exit 3")[2]
        self.assertIn("`exit 3` ended with 3.", err)

    def test_demo_runs_nothing(self):
        r = run_cli("watch", "--demo", "--exec", "echo should-not-run | tr s S")
        self.assertIn("nothing was actually done", r.stdout)
        self.assertNotIn("Should-not-run", r.stdout)

import json
import unittest

from tests.helpers import run_cli


class Demo(unittest.TestCase):
    def test_list(self):
        r = run_cli("--demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 spirits are present", r.stdout)
        self.assertIn("held by python3 (pid 1187)", r.stdout)
        self.assertIn("also known as /dev/ball-balancer", r.stdout)

    def test_list_json(self):
        d = json.loads(run_cli("list", "--json", "--demo").stdout)
        self.assertEqual([p["name"] for p in d], ["ttyUSB0", "ttyUSB1", "ttyACM0", "ttyACM1"])
        self.assertEqual(d[3]["held_by"][1]["comm"], "screen")
        self.assertEqual(d[0]["usb_id"], "10c4:ea60")

    def test_turkish(self):
        r = run_cli("--demo", lang="tr")
        self.assertIn("4 ruh var", r.stdout)
        self.assertIn("kullanım", run_cli("--demo", "nope", lang="tr").stderr)

    def test_baud(self):
        r = run_cli("baud", "ttyUSB0", "--demo")
        self.assertEqual(r.returncode, 0)
        self.assertIn("115200 baud", r.stdout)
        self.assertIn("native usb", run_cli("baud", "selfright", "--demo").stdout)

    def test_busy(self):
        r = run_cli("listen", "ttyACM1", "--demo")
        self.assertEqual(r.returncode, 4)
        self.assertIn("port-medium free ttyACM1", r.stderr)

    def test_baud_walks_past_the_noise(self):
        r = run_cli("baud", "ttyUSB1", "--demo", "--patience", "0.3")
        self.assertEqual(r.returncode, 0)
        self.assertIn("→ 9600 baud", r.stdout)

    def test_which_one(self):
        r = run_cli("listen", "--demo")
        self.assertEqual(r.returncode, 2)
        self.assertIn("say which one", r.stderr)

    def test_no_such_port(self):
        r = run_cli("listen", "ttyUSB7", "--demo")
        self.assertEqual(r.returncode, 3)
        self.assertIn("ttyUSB0, ttyUSB1", r.stderr)

    def test_name_dry_run(self):
        r = run_cli("name", "ttyUSB1", "nano", "--dry-run", "--demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('SYMLINK+="nano"', r.stdout)
        self.assertIn("usb socket", r.stdout)

    def test_name_list_and_bad_alias(self):
        self.assertIn("not here right now", run_cli("name", "--demo").stdout)
        self.assertEqual(run_cli("name", "ttyUSB0", "tty-bad", "--demo").returncode, 2)

    def test_name_needs_yes_without_terminal(self):
        r = run_cli("name", "ttyUSB0", "x", "--demo", stdin="")
        self.assertIn("--yes", r.stderr)

    def test_free_and_doctor(self):
        self.assertIn("SIGTERM", run_cli("free", "ttyACM1", "-y", "--demo").stdout)
        r = run_cli("doctor", "--demo")
        self.assertEqual(r.returncode, 1)
        self.assertIn("brltty", r.stdout)
        self.assertEqual(json.loads(run_cli("doctor", "--json", "--demo").stdout)["ports"][0], "ttyUSB0")

    def test_listen_answers(self):
        r = run_cli("listen", "ball-balancer", "-b", "115200", "--demo", stdin="hello\n")
        self.assertIn("who's there?", r.stdout)

    def test_watch(self):
        r = run_cli("watch", "--demo")
        self.assertIn("arrived: ttyACM0", r.stdout)
        self.assertIn("left: ttyUSB0", r.stdout)

    def test_help_and_version(self):
        self.assertIn("exit codes", run_cli("--help").stdout)
        self.assertIn("port-medium 0.", run_cli("--version").stdout)

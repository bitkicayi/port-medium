import contextlib
import hashlib
import io
import os
import struct
import tempfile
import unittest

from port_medium import cli, crash, i18n
from tests.helpers import run_cli
from tests.test_follow import Desk, listen

XT = "Backtrace: 0x42010a34:0x3fcebc50 0x40000400:0x3fcebc70 0x42045d24:0x3fcebc90"
RV = "MEPC    : 0x42007a2c  RA      : 0x42007a2a  SP      : 0x3fc8f0e0  GP      : 0x3fc8b400"

# an addr2line that has read one small firmware: 0x42010a34 is in loop(), inlined; 0x40000400 is rom
TOOL = """#!/bin/sh
shift 3
for a in "$@"; do case $a in
  0x42010a34) echo 'boom() at /p/main.cpp:9'; echo ' (inlined by) loop() at /p/main.cpp:21';;
  0x42045d24) echo 'app_main at /p/core.cpp:56';;
  0x42007a29) echo 'caller at /p/rv.c:3';;
  *) echo '?? ??:0';;
esac; done
"""


class Fixture(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.elf = self.make_elf("fw.elf", crash.XTENSA)
        bindir = os.path.join(self.dir, ".platformio/packages/toolchain-xtensa-esp-elf/bin")
        os.makedirs(bindir)
        self.tool = os.path.join(bindir, "xtensa-esp-elf-addr2line")
        with open(self.tool, "w") as f:
            f.write(TOOL)
        os.chmod(self.tool, 0o755)

    def make_elf(self, name, mach):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(b"\x7fELF\x01\x01\x01" + b"\0" * 9 + struct.pack("<HH", 2, mach) + b"\0" * 32)
        return path

    def decode(self, *chunks):
        d = crash.Decoder(self.elf, self.tool)
        for c in chunks:
            d.hear(c)
        d.finish()
        return d.answers()


class Addresses(unittest.TestCase):
    def shown(self, line):
        return [f"{a:x}" for a, _b in crash.addresses(line)]

    def test_what_a_crash_looks_like(self):
        self.assertEqual(self.shown(XT), ["42010a34", "40000400", "42045d24"])
        self.assertEqual(self.shown("\x1b[31m" + XT + " |<-CORRUPTED\x1b[0m\r"), ["42010a34", "40000400", "42045d24"])
        self.assertEqual(self.shown("Backtrace:0x400d1234:0x3ffb1f30"), ["400d1234"])
        self.assertEqual(crash.addresses(RV), [(0x42007a2c,) * 2, (0x42007a2a, 0x42007a29)])
        self.assertEqual(self.shown("epc1=0x40201234 epc2=0x00000000 epc3=0x00000000"), ["40201234"])

    def test_what_does_not(self):
        for line in ("heap at 0x3ffb1f30:0x3ffb1f30", "epc1=0x00000000", "Backtrace: none", "I (312) wifi: ok", ""):
            self.assertEqual(self.shown(line), [], line)


class Decode(Fixture):
    def test_in_pieces(self):
        text, = self.decode("Guru Meditation\r\n" + XT[:30], XT[30:] + "\r\nRebooting...\r\n")
        self.assertEqual(text.split("\n")[1:], [
            "  0x42010a34  boom() at /p/main.cpp:9",
            "              (inlined by) loop() at /p/main.cpp:21",
            "  0x42045d24  app_main at /p/core.cpp:56"])

    def test_return_address_means_the_call_before_it(self):
        self.assertIn("0x42007a2a  caller at /p/rv.c:3", self.decode(RV + "\n")[0])

    def test_nothing_in_the_elf(self):
        self.assertIn("none of those addresses", self.decode("epc1=0x40201234\n")[0])

    def test_broken_tool(self):
        with open(self.tool, "w") as f:
            f.write("#!/bin/sh\necho 'file format not recognized' >&2; exit 1\n")
        self.assertIn("file format not recognized", self.decode(XT + "\n")[0])

    def test_the_wrong_elf_is_noticed_once(self):
        with open(self.elf, "rb") as f:
            right = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(self.decode(f"ELF file SHA256: {right[:9]}\n", "ELF file SHA256: 0000000000000000\n"), [])
        self.assertEqual(len(self.decode("ELF file SHA256: abcdef012\n" * 2)), 1)


class FindTool(Fixture):
    def test_toolchain_beats_the_plain_one(self):
        env = {"HOME": self.dir, "PATH": "/usr/bin:/bin"}
        self.assertEqual(crash.find_tool(crash.XTENSA, env), self.tool)

    def test_missing(self):
        with self.assertRaises(crash.BadElf) as e:
            crash.find_tool(crash.RISCV, {"HOME": self.dir, "PATH": self.dir})
        self.assertIn("riscv32-esp-elf-addr2line", str(e.exception))

    def test_not_an_esp(self):
        with self.assertRaises(crash.BadElf):
            crash.find_tool(crash.machine(self.make_elf("arm.elf", 40)))


class Listening(Fixture):
    def test_a_grep_never_hides_a_crash(self):
        import re
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            p = cli.Printer(False, False, None, re.compile("nothing"), crash.Decoder(self.elf, self.tool))
            p(f"hello\r\n{XT}\r\n".encode())
            p.finish()
        self.assertEqual(out.getvalue(), XT + "\n")
        self.assertIn("boom() at /p/main.cpp:9", err.getvalue())

    def test_an_answer_does_not_cut_a_line_in_half(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            p = cli.Printer(False, False, None, None, crash.Decoder(self.elf, self.tool))
            p(f"{XT}\r\nets Jul 29".encode())
            p.crash.finish()
            p.tick()
            self.assertEqual(err.getvalue(), "")
            p(b" 2019\r\n")
            p.tick()
        self.assertIn("boom()", err.getvalue())

    def test_command_line(self):
        r = run_cli("listen", "ttyUSB0", "--demo", "--elf", "/nonexistent.elf")
        self.assertEqual((r.returncode, "Traceback" in r.stderr), (1, False))
        self.assertIn("isn't an elf file", run_cli("listen", "ttyUSB0", "--demo", "--elf", __file__).stderr)
        self.assertEqual(run_cli("listen", "ttyUSB0", "--demo", "--elf", self.elf, "--hex").returncode, 2)

    def test_crash_then_gone(self):
        """A native usb board says its last words and drops off the bus: they're still translated."""
        desk = Desk(unplug_at=2)
        orig = desk.open

        def open_(port, baud=115200, exclusive=True):
            s = orig(port, baud, exclusive)
            read = s.read
            s.read = lambda t: read(t) or ((XT + "\r\n").encode() if s.n == 0 else b"")
            return s
        desk.open = open_
        old, os.environ["HOME"] = os.environ["HOME"], self.dir
        try:
            _rc, _desk, err = listen(desk, elf=self.elf, follow=False)
        finally:
            os.environ["HOME"] = old
        self.assertIn("boom() at /p/main.cpp:9", err)

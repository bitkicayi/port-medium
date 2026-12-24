"""Last words, translated: the addresses an esp prints when it crashes, as functions and line numbers.

The elf file knows which line became which address; addr2line, from the same toolchain that built it,
does the reading. It takes a moment on a big elf, and the board is already rebooting and talking,
so it happens in a thread and the answer is picked up when it's ready.
"""
from __future__ import annotations

import glob
import hashlib
import os
import queue
import re
import shutil
import struct
import subprocess
import threading
import time

from .i18n import _

XTENSA, RISCV = 94, 243
_PREFIXES = {
    XTENSA: ("xtensa-esp-elf", "xtensa-esp32-elf", "xtensa-esp32s3-elf", "xtensa-esp32s2-elf", "xtensa-lx106-elf"),
    RISCV: ("riscv32-esp-elf", "riscv32-unknown-elf"),
}
_HEX = r"0x[0-9a-fA-F]{8}"
_BACKTRACE = re.compile(r"Backtrace:\s*(0x.*)")                         # xtensa: pc:sp pc:sp ...
_FRAME = re.compile(rf"({_HEX}):{_HEX}")
_RISCV = re.compile(rf"MEPC\s*:\s*({_HEX})\s+RA\s*:\s*({_HEX})")        # c3, c6: no backtrace, but these two
_LX106 = re.compile(rf"\bepc1=({_HEX})")                                # esp8266
_SHA = re.compile(r"ELF file SHA256:\s*([0-9a-fA-F]{8,64})")


class BadElf(Exception):
    """With a sentence for the user inside."""


def addresses(line: str) -> list[tuple[int, int]]:
    """(address as printed, address to look up) for every frame in this line."""
    m = _BACKTRACE.search(line)
    if m:
        return [(int(a, 16),) * 2 for a in _FRAME.findall(m[1])]
    m = _RISCV.search(line)
    if m:
        pc, ra = int(m[1], 16), int(m[2], 16)
        return [(pc, pc)] + ([(ra, ra - 1)] if ra else [])              # ra is where it returns to: one past the call
    m = _LX106.search(line)
    return [(int(m[1], 16),) * 2] if m and int(m[1], 16) else []


def machine(elf: str) -> int:
    try:
        with open(elf, "rb") as f:
            head = f.read(20)
    except OSError as e:
        raise BadElf(_("elf_unreadable", path=elf, err=e.strerror or e)) from e
    if len(head) < 20 or head[:4] != b"\x7fELF":
        raise BadElf(_("elf_not_elf", path=elf))
    return struct.unpack_from("<H", head, 18)[0]


def find_tool(mach: int, env=None) -> str:
    env = os.environ if env is None else env
    if mach not in _PREFIXES:
        raise BadElf(_("elf_not_esp"))
    home = env.get("HOME", "")
    pio = env.get("PLATFORMIO_CORE_DIR") or os.path.join(home, ".platformio")
    idf = env.get("IDF_TOOLS_PATH") or os.path.join(home, ".espressif")
    dirs = [d for pattern in (os.path.join(pio, "packages/toolchain-*/bin"), os.path.join(idf, "tools/*/*/*/bin"),
                              os.path.join(home, ".arduino15/packages/*/tools/*/*/bin"))
            for d in sorted(glob.glob(pattern), reverse=True)]
    path = os.pathsep.join([env.get("PATH", ""), *dirs])
    # the plain ones come last: they read any elf, but may only know the function, not the line
    for name in [p + "-addr2line" for p in _PREFIXES[mach]] + ["llvm-addr2line", "addr2line"]:
        tool = shutil.which(name, path=path)
        if tool:
            return tool
    raise BadElf(_("elf_no_tool", name=_PREFIXES[mach][0] + "-addr2line"))


def look_up(tool: str, elf: str, frames: list[tuple[int, int]], run=subprocess.run) -> list[str]:
    """One line per known frame, more where functions were inlined. Rom addresses aren't in the elf; they're left out."""
    r = run([tool, "-pfiC", "-e", elf, *(hex(a) for _shown, a in frames)], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise OSError(r.stderr.strip() or f"{os.path.basename(tool)}: {r.returncode}")
    out, i, known = [], -1, False
    for line in r.stdout.splitlines():
        if not line.startswith(" (inlined by)"):
            i += 1
            known = not line.startswith("??") and i < len(frames)
            if known:
                out.append(f"{frames[i][0]:#010x}  {line}")
        elif known:
            out.append(" " * 11 + line)
    return out


class Decoder:
    HOLD = 1.0                  # seconds an answer waits for the board to finish its line

    def __init__(self, elf: str, tool: str | None = None):
        self.elf, self.tool = elf, tool or find_tool(machine(elf))
        self.line = ""
        self.todo, self.done = queue.Queue(), queue.Queue()
        self.warned = set()
        threading.Thread(target=self._work, daemon=True).start()

    @staticmethod
    def cares(line: str) -> bool:
        return bool(addresses(line))

    def hear(self, text: str):
        """Everything the board says, in whatever pieces it arrives."""
        *lines, self.line = (self.line + text).split("\n")
        self.line = self.line[-8192:]
        for ln in lines:
            sha = _SHA.search(ln)
            frames = addresses(ln)
            if frames:
                self.todo.put(("frames", frames))
            elif sha and sha[1].strip("0") and sha[1] not in self.warned:       # all zeros: the build didn't say
                self.warned.add(sha[1])
                self.todo.put(("sha", sha[1].lower()))

    def _work(self):
        while True:
            what, arg = self.todo.get()
            try:
                text = self._frames(arg) if what == "frames" else self._sha(arg)
            except (OSError, subprocess.SubprocessError) as e:
                text = _("crash_failed", err=e)
            if text:
                self.done.put((time.monotonic(), text))
            self.todo.task_done()

    def _frames(self, frames):
        found = look_up(self.tool, self.elf, frames)
        return "\n".join([_("crash_title"), *("  " + f for f in found)]) if found else _("crash_unknown", path=self.elf)

    def _sha(self, said):
        h = hashlib.sha256()
        with open(self.elf, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        return None if h.hexdigest().startswith(said) else _("crash_other_elf", path=self.elf)

    def answers(self, now: bool = True) -> list[str]:
        """What's ready. now=False: only what has waited long enough already."""
        out = []
        while self.done.queue and (now or time.monotonic() - self.done.queue[0][0] > self.HOLD):
            out.append(self.done.get()[1])
        return out

    def finish(self, timeout: float = 5.0):
        """Give what's being looked up a chance to be said before we go."""
        end = time.monotonic() + timeout
        while self.todo.unfinished_tasks and time.monotonic() < end:
            time.sleep(0.02)

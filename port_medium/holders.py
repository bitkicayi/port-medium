"""Who has the port open. /proc/<pid>/fd for our own processes; other users' hands are hidden,
but their names (/proc/<pid>/comm) are not, so the usual suspects can still be named."""
from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass

# processes that grab serial ports without asking, usually as root
SUSPECTS = {"ModemManager", "brltty", "gpsd"}


@dataclass
class Holder:
    pid: int
    comm: str
    cmdline: str
    sure: bool          # False: a root-owned suspect we couldn't look inside

    def as_json(self):
        return asdict(self)


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def find(dev: str, root: str = "/") -> list[Holder]:
    proc = os.path.join(root, "proc")
    target = os.path.realpath(os.path.join(root, dev.lstrip("/")))
    out = []
    try:
        pids = [int(p) for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return out
    me = os.getpid()
    for pid in sorted(pids):
        if pid == me:
            continue
        base = os.path.join(proc, str(pid))
        comm = (_read(os.path.join(base, "comm")) or b"?").decode(errors="replace").strip()
        cmd = (_read(os.path.join(base, "cmdline")) or b"").replace(b"\0", b" ").decode(errors="replace").strip()
        fddir = os.path.join(base, "fd")
        try:
            fds = os.listdir(fddir)
        except PermissionError:
            if comm in SUSPECTS:
                out.append(Holder(pid, comm, cmd, sure=False))
            continue
        except OSError:
            continue
        for fd in fds:
            try:
                link = os.readlink(os.path.join(fddir, fd))
            except OSError:
                continue
            if link == dev or os.path.join(root, link.lstrip("/")) == target:
                out.append(Holder(pid, comm, cmd, sure=True))
                break
    return out


def hint_key(h: Holder) -> str:
    """i18n key for a sentence about who this is and how to make it let go."""
    c, cmd = h.comm, h.cmdline.lower()
    if c == "ModemManager":
        return "hint_mm"
    if c == "brltty":
        return "hint_brltty"
    if c in ("screen", "SCREEN"):
        return "hint_screen"
    if c in ("minicom", "picocom", "tio", "cu", "putty", "gtkterm", "cutecom", "moserial"):
        return "hint_term"
    if "monitor" in cmd and ("pio" in cmd or "platformio" in cmd or "idf.py" in cmd):
        return "hint_pio"
    if "esptool" in cmd:
        return "hint_esptool"
    if any(w in cmd for w in ("mpremote", "rshell", "ampy", "thonny")):
        return "hint_mpy"
    if "odrivetool" in cmd:
        return "hint_odrive"
    if any(w in c.lower() for w in ("arduino", "serial-monitor")) or "arduino" in cmd:
        return "hint_arduino"
    if c in ("code", "code-oss", "codium"):
        return "hint_vscode"
    if c == "port-medium" or "port_medium" in cmd:
        return "hint_self"
    return "hint_other"


# ---------------------------------------------------------------- flashers
# programs that are about to open a serial port to write firmware. their command lines are
# readable for everyone (even root's), so we can see them coming, usually before they open the port.

_DEV = re.compile(r"/dev/[\w.:+@-]+(?:/[\w.:+@-]+)*")


def _is_flasher(cmd: str) -> bool:
    words = cmd.lower().replace("=", " ").split()
    text = " ".join(words)
    names = {os.path.basename(w) for w in words[:4]}
    if names & {"esptool", "esptool.py", "esptool.exe"}:                 # also `python3 -m esptool`
        return True
    if names & {"avrdude", "stm32flash", "bossac", "bossac.exe"}:
        return True
    if names & {"pio", "platformio"} or "platformio" in text.split(" run")[0]:
        return "upload" in words and ("-t" in words or "--target" in words)
    if any(os.path.basename(w) in ("idf.py", "idf") for w in words[:3]):
        return any(w in ("flash", "app-flash", "bootloader-flash", "partition-table-flash") for w in words)
    if "arduino-cli" in names:
        return "upload" in words
    return False


def _mentioned(cmd: str, root: str) -> list[str]:
    """Port basenames a command line names (resolved through aliases), in order."""
    out = []
    for m in _DEV.findall(cmd):
        real = os.path.realpath(os.path.join(root, m.lstrip("/")))
        out.append(os.path.basename(real))
    return out


@dataclass
class Flasher:
    pid: int
    comm: str
    cmdline: str


def flashers(port, root: str = "/") -> list[Flasher]:
    """Flashers aimed at this port, or at no port in particular (they auto-detect, and might pick ours)."""
    proc = os.path.join(root, "proc")
    out = []
    try:
        pids = [int(p) for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return out
    me = os.getpid()
    for pid in pids:
        if pid == me:
            continue
        base = os.path.join(proc, str(pid))
        raw = _read(os.path.join(base, "cmdline"))
        if not raw:
            continue
        cmd = raw.replace(b"\0", b" ").decode(errors="replace").strip()
        if not _is_flasher(cmd):
            continue
        named = _mentioned(cmd, root)
        if named and port.name not in named:
            continue                                  # it's after another board
        comm = (_read(os.path.join(base, "comm")) or b"?").decode(errors="replace").strip()
        out.append(Flasher(pid, comm, cmd))
    return sorted(out, key=lambda f: f.pid)

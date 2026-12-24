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

_PYTHON = re.compile(r"^(python|pypy)[\d.]*$")
_SHELLS = {"sh", "bash", "dash", "zsh"}
_DEV = re.compile(r"^(?:-\w|--?[\w-]+=)?(/dev/[\w.:+@/-]+)$")       # /dev/x, -P/dev/x, --port=/dev/x

_ANY = {"esptool", "avrdude", "stm32flash", "bossac", "teensy_loader_cli"}     # flashing is all they do
_WHEN = {                                                         # these do other things too
    "idf": {"flash", "app-flash", "bootloader-flash", "partition-table-flash"},
    "arduino-cli": {"upload"},
    "espflash": {"flash", "write-bin", "erase-flash", "erase-parts", "erase-region", "read-flash", "board-info"},
    "esphome": {"run", "upload"},
    "west": {"flash"},
    "picotool": {"load", "erase", "reboot"},
}
_WHEN["cargo-espflash"] = _WHEN["espflash"]
_USB_ONLY = {"picotool", "teensy_loader_cli"}       # they never name a port, and can't reach past a uart bridge


def program(argv: list[str]) -> tuple[str, list[str]]:
    """What is really running, and its arguments: looks past `python3 -u` and `python3 -m`.
    An editor with esptool.py open is an editor."""
    if not argv:
        return "", []
    name, i = os.path.basename(argv[0]), 1
    if not _PYTHON.match(name) and name not in _SHELLS:
        return name, argv[1:]
    while i < len(argv) and argv[i].startswith("-"):
        if argv[i] == "-m" and name not in _SHELLS:
            return (argv[i + 1], argv[i + 2:]) if i + 1 < len(argv) else (name, [])
        if re.match(r"-\w*c$", argv[i]):                              # -c 'code': no script to name
            return name, []
        i += 2 if argv[i] in ("-W", "-X") else 1
    if i >= len(argv):
        return name, []
    script = os.path.basename(argv[i])
    if script == "__main__.py":
        script = os.path.basename(os.path.dirname(argv[i]))
    return script, argv[i + 1:]


def _tool(name: str) -> str:
    return re.sub(r"\.(py|exe)$", "", name.lower())


def _is_flasher(argv: list[str]) -> bool:
    name, args = program(argv)
    tool = _tool(name)
    words = [w for a in args for w in a.lower().split("=", 1)]
    if tool in _ANY:
        return True
    if tool in ("pio", "platformio"):
        return "-tupload" in words or ("upload" in words and ("-t" in words or "--target" in words))
    if tool == "esphome":
        to = [b for a, b in zip(words, words[1:]) if a == "--device"]
        if to and not any(d.startswith("/dev/") for d in to):
            return False                                          # over wifi: nobody needs the port
    return bool(_WHEN.get(tool, set()) & set(words))


def _mentioned(argv: list[str], root: str) -> list[str]:
    """Port basenames a command line names (resolved through aliases), in order."""
    out = []
    for m in filter(None, map(_DEV.match, argv)):
        real = os.path.realpath(os.path.join(root, m.group(1).lstrip("/")))
        out.append(os.path.basename(real))
    return out


@dataclass
class Flasher:
    pid: int
    comm: str
    cmdline: str
    name: str = ""      # 'esptool.py', 'pio': what to call it (comm is often just python3)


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
        argv = raw.rstrip(b"\0").decode(errors="replace").split("\0")
        if not _is_flasher(argv):
            continue
        name = program(argv)[0]
        if _tool(name) in _USB_ONLY and not port.native:
            continue
        named = _mentioned(argv, root)
        if named and port.name not in named:
            continue                                  # it's after another board
        comm = (_read(os.path.join(base, "comm")) or b"?").decode(errors="replace").strip()
        out.append(Flasher(pid, comm, " ".join(argv), name))
    return sorted(out, key=lambda f: f.pid)

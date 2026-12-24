"""Finding serial ports: /sys/class/tty for the facts, /dev for the names, udevadm for the rest.

Everything takes a `root` so tests can build a small fake /sys and /dev in a temp dir.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
from dataclasses import asdict, dataclass, field

from . import boards


@dataclass
class Port:
    name: str                       # ttyUSB0
    dev: str                        # /dev/ttyUSB0
    kind: str                       # "usb" or "uart" (built-in)
    driver: str | None = None
    vid: str | None = None
    pid: str | None = None
    manufacturer: str | None = None
    product: str | None = None
    serial: str | None = None
    location: str | None = None     # usb bus path, e.g. 1-1.2
    interface: int | None = None
    links: list[str] = field(default_factory=list)
    chip: str | None = None
    boards: str | None = None
    native: bool = False
    mark: tuple | None = field(default=None, repr=False)     # which incarnation of an exotic device this is

    @property
    def identity(self) -> tuple:
        """What stays the same when the board is unplugged and comes back."""
        if self.kind != "usb":
            return (self.kind, self.name)            # soldered to the motherboard: the name is the socket
        if self.serial and not boards.weak_serial(self.serial):
            return (self.vid, self.pid, self.serial, self.interface)
        return (self.vid, self.pid, self.location, self.interface)

    def as_json(self) -> dict:
        d = asdict(self)
        del d["mark"]
        d["usb_id"] = f"{self.vid}:{self.pid}" if self.vid else None
        return d


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip() or None
    except OSError:
        return None


def natural_key(name: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def _links(root: str, name: str) -> list[str]:
    """/dev/serial/by-id/*, /dev/serial/by-path/* and our own /dev/<alias> symlinks pointing at name."""
    dev = os.path.join(root, "dev")
    target = os.path.join(dev, name)
    out = []
    for d in ("serial/by-id", "serial/by-path", ""):
        full = os.path.join(dev, d)
        try:
            entries = sorted(os.listdir(full))
        except OSError:
            continue
        for e in entries:
            if not d and e in ("stdin", "stdout", "stderr", "fd", "core"):
                continue
            p = os.path.join(full, e)
            if not os.path.islink(p):
                continue
            if os.path.realpath(p) == os.path.realpath(target):
                out.append("/" + os.path.relpath(p, root))
    return out


def scan(root: str = "/") -> list[Port]:
    base = os.path.join(root, "sys/class/tty")
    try:
        names = os.listdir(base)
    except OSError:
        return []
    ports = []
    for name in sorted(names, key=natural_key):
        devlink = os.path.join(base, name, "device")
        if not os.path.exists(devlink):
            continue                                  # virtual: tty1, pts, console
        real = os.path.realpath(devlink)
        if os.path.basename(real) == "serial8250" or _read(os.path.join(base, name, "type")) == "0":
            continue                                  # the 32 ttyS placeholders every pc has (uart type 0: none)
        drv = os.path.join(devlink, "driver")
        driver = os.path.basename(os.path.realpath(drv)) if os.path.exists(drv) else None
        usb = intf = None
        p = real
        while True:
            if intf is None and os.path.exists(os.path.join(p, "bInterfaceNumber")):
                intf = p
            if os.path.exists(os.path.join(p, "idVendor")):
                usb = p
                break
            parent = os.path.dirname(p)
            if parent == p or len(parent) < len(root):
                break
            p = parent
        port = Port(name=name, dev="/dev/" + name, kind="usb" if usb else "uart", driver=driver)
        if usb:
            port.vid = _read(os.path.join(usb, "idVendor"))
            port.pid = _read(os.path.join(usb, "idProduct"))
            port.manufacturer = _read(os.path.join(usb, "manufacturer"))
            port.product = _read(os.path.join(usb, "product"))
            port.serial = _read(os.path.join(usb, "serial"))
            port.location = os.path.basename(usb)
            if intf:
                n = _read(os.path.join(intf, "bInterfaceNumber"))
                port.interface = int(n, 16) if n else None
            port.chip, port.boards, port.native = boards.guess(port.vid, port.pid, driver)
        port.links = _links(root, name)
        ports.append(port)
    return sorted(ports, key=lambda p: p.kind != "usb")      # the boards first, the motherboard after


def exotic(path: str, root: str = "/") -> Port | None:
    """A character device sysfs doesn't list: a pty, a socat link."""
    full = os.path.join(root, path.lstrip("/"))
    try:
        if not stat.S_ISCHR(os.stat(full).st_mode):
            return None
        st = os.lstat(full)
    except OSError:
        return None
    return Port(name=path, dev=path, kind="other", mark=(st.st_ino, st.st_ctime_ns))


def again(port: Port, left: bool = True, root: str = "/") -> Port | None:
    """The same exotic device, if it's here. After it left, a link counts only once it's been made anew:
    a stale one may point at a pty number that belongs to somebody else's terminal by now."""
    back = exotic(port.dev, root)
    if back and left and back.mark == port.mark and os.path.islink(os.path.join(root, port.dev.lstrip("/"))):
        return None
    return back


class NotFound(Exception):
    pass


class Ambiguous(Exception):
    def __init__(self, ports):
        super().__init__("ambiguous")
        self.ports = ports


def resolve(arg: str | None, ports: list[Port], root: str = "/") -> Port:
    """'ttyUSB0', 'USB0', '/dev/ttyUSB0', an alias like 'esp-cam', a by-id path, or nothing (if only one)."""
    if not arg:
        if len(ports) == 1:
            return ports[0]
        if not ports:
            raise NotFound(None)
        raise Ambiguous(ports)
    by_name = {p.name: p for p in ports}
    for cand in (arg, "tty" + arg):
        if cand in by_name:
            return by_name[cand]
    path = arg if arg.startswith("/") else os.path.join("/dev", arg)
    real = os.path.realpath(os.path.join(root, path.lstrip("/")))
    if os.path.basename(real) in by_name:
        return by_name[os.path.basename(real)]
    for p in ports:
        if path in p.links:
            return p
    port = exotic(arg, root) if arg.startswith("/") else None
    if port:
        return port
    raise NotFound(arg)


def udev_props(dev: str, run=subprocess.run) -> dict[str, str]:
    try:
        r = run(["udevadm", "info", "-q", "property", "-n", dev], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return {}
    if r.returncode != 0:
        return {}
    out = {}
    for line in r.stdout.splitlines():
        k, sep, v = line.partition("=")
        if sep:
            out[k] = v
    return out

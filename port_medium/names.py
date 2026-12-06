"""Permanent names: one udev rule per board, so /dev/esp-cam is the esp-cam no matter which
ttyUSBn the kernel hands out today. All rules live in one file we own and nothing else."""
from __future__ import annotations

import datetime
import os
import re
import subprocess
from dataclasses import dataclass

from . import boards

RULES = "/etc/udev/rules.d/99-port-medium.rules"
HEADER = "# written by port-medium. one board per pair of lines. `port-medium name --forget NAME` removes one.\n"
ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE = re.compile(r"^[A-Za-z0-9._:+/-]+$")


class BadAlias(Exception):
    pass


class NoAnchor(Exception):
    """No usable serial number and no physical usb path either: nothing to tie a name to."""


@dataclass
class Rule:
    alias: str
    line: str
    by_socket: bool        # tied to the usb socket, not the board


def check_alias(alias: str, root: str = "/", existing: dict | None = None):
    if not ALIAS_RE.match(alias) or alias.startswith("tty"):
        raise BadAlias("format")
    p = os.path.join(root, "dev", alias)
    if os.path.lexists(p) and alias not in (existing or {}):
        raise BadAlias("taken")


def make_rule(port, props: dict, alias: str) -> Rule:
    vid = props.get("ID_VENDOR_ID") or port.vid
    pid = props.get("ID_MODEL_ID") or port.pid
    if not vid or not pid:
        raise NoAnchor()
    parts = ['SUBSYSTEM=="tty"', f'ENV{{ID_VENDOR_ID}}=="{vid}"', f'ENV{{ID_MODEL_ID}}=="{pid}"']
    serial = props.get("ID_SERIAL_SHORT") or port.serial
    by_socket = False
    if serial and not boards.weak_serial(serial) and _SAFE.match(serial):
        parts.append(f'ENV{{ID_SERIAL_SHORT}}=="{serial}"')
    else:
        path = props.get("ID_PATH")
        if not path or not _SAFE.match(path):
            raise NoAnchor()
        parts.append(f'ENV{{ID_PATH}}=="{path}"')
        by_socket = True
    iface = props.get("ID_USB_INTERFACE_NUM")
    if iface and _SAFE.match(iface):
        parts.append(f'ENV{{ID_USB_INTERFACE_NUM}}=="{iface}"')
    parts += [f'SYMLINK+="{alias}"', 'ENV{ID_MM_DEVICE_IGNORE}="1"']
    return Rule(alias, ", ".join(parts), by_socket)


def parse(text: str) -> dict[str, tuple[str, str]]:
    """alias -> (comment line, rule line), in file order."""
    out = {}
    comment = ""
    for line in text.splitlines():
        if line.startswith("# port-medium:"):
            comment = line
            continue
        m = re.search(r'SYMLINK\+="([^"]+)"', line)
        if m and not line.startswith("#"):
            out[m.group(1)] = (comment, line)
            comment = ""
    return out


def render(entries: dict[str, tuple[str, str]]) -> str:
    s = HEADER
    for _, (comment, line) in entries.items():
        s += "\n" + (comment + "\n" if comment else "") + line + "\n"
    return s


def read(path: str = RULES) -> dict[str, tuple[str, str]]:
    try:
        with open(path, encoding="utf-8") as f:
            return parse(f.read())
    except OSError:
        return {}


def with_rule(entries, rule: Rule, port) -> dict:
    out = dict(entries)
    what = " ".join(x for x in (port.manufacturer, port.product) if x) or port.chip or port.name
    stamp = datetime.date.today().isoformat()
    out[rule.alias] = (f"# port-medium: {rule.alias} = {what} ({port.vid}:{port.pid}, {stamp})", rule.line)
    return out


def write(text: str, path: str = RULES, run=subprocess.run) -> bool:
    """Writes the rules file and asks udev to look again. Uses sudo when we aren't root."""
    sudo = [] if os.geteuid() == 0 else ["sudo"]
    r = run(sudo + ["tee", path], input=text, text=True, stdout=subprocess.DEVNULL)
    if r.returncode != 0:
        return False
    run(sudo + ["udevadm", "control", "--reload-rules"])
    run(sudo + ["udevadm", "trigger", "--action=add", "--subsystem-match=tty"])
    return True

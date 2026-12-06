"""Why the board isn't showing up, or shows up and won't talk. Each check returns findings:
(level, i18n key, kwargs) with level "ok", "warn" or "bad"."""
from __future__ import annotations

import grp
import os
import pwd
import re
import subprocess

Finding = tuple[str, str, dict]


def check_dialout(uid=None, groups=None, getgr=grp.getgrnam, getpw=pwd.getpwuid) -> Finding:
    uid = os.getuid() if uid is None else uid
    if uid == 0:
        return ("ok", "dr_root", {})
    try:
        g = getgr("dialout")
    except KeyError:
        return ("warn", "dr_no_dialout_group", {})
    user = getpw(uid).pw_name
    active = g.gr_gid in (os.getgroups() if groups is None else groups)
    member = user in g.gr_mem or getpw(uid).pw_gid == g.gr_gid
    if active:
        return ("ok", "dr_dialout_ok", {})
    if member:
        return ("warn", "dr_dialout_relog", {})
    return ("bad", "dr_dialout_missing", {"user": user})


def _running(name: str, root: str = "/") -> bool:
    proc = os.path.join(root, "proc")
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return False
    for p in pids:
        try:
            with open(os.path.join(proc, p, "comm")) as f:
                if f.read().strip() == name:
                    return True
        except OSError:
            continue
    return False


def check_brltty(root: str = "/") -> Finding | None:
    rules = ("usr/lib/udev/rules.d/85-brltty.rules", "lib/udev/rules.d/85-brltty.rules")
    installed = os.path.exists(os.path.join(root, "usr/bin/brltty")) or any(
        os.path.exists(os.path.join(root, r)) for r in rules)
    if not installed:
        return None
    return ("bad" if _running("brltty", root) else "warn", "dr_brltty", {})


def check_modemmanager(root: str = "/") -> Finding | None:
    if _running("ModemManager", root):
        return ("warn", "dr_mm", {})
    return None


def kernel_log(run=subprocess.run) -> list[str]:
    for cmd in (["journalctl", "-k", "-b", "--no-pager", "-o", "cat", "-n", "2000"], ["dmesg"]):
        try:
            r = run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.splitlines()
    return []


_EVENTS = re.compile(r"(converter now (attached to|disconnected from) tty\w+|cdc_acm .*: tty\w+: USB ACM device|"
                     r"claimed by \w+ while 'brltty'|device descriptor read|not accepting address|over-current)")
_TROUBLE = {
    "dr_k_enum": re.compile(r"device descriptor read|device not accepting address|unable to enumerate USB device"),
    "dr_k_power": re.compile(r"over-current|overcurrent"),
    "dr_k_brltty": re.compile(r"claimed by \w+ while 'brltty'"),
}


def read_kernel(lines: list[str], last: int = 8) -> tuple[list[str], list[Finding]]:
    events = [ln.strip() for ln in lines if _EVENTS.search(ln)][-last:]
    findings = []
    text = "\n".join(lines[-2000:])
    for key, rx in _TROUBLE.items():
        if rx.search(text):
            findings.append(("bad", key, {}))
    return events, findings


def run_all(ports, world) -> tuple[list[Finding], list[str]]:
    f: list[Finding] = [world.dialout()]
    for extra in (world.brltty(), world.modemmanager()):
        if extra:
            f.append(extra)
    log = world.kernel_log()
    events, kf = read_kernel(log)
    f += kf
    if not ports:
        f.append(("bad", "dr_no_ports", {}))
    for p in ports:
        if not world.can_open(p):
            f.append(("bad", "dr_no_access", {"port": p.name}))
    if not log:
        f.append(("warn", "dr_no_log", {}))
    return f, events

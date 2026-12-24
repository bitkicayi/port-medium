"""port-medium: the command line. Chatter goes to stderr when stdout carries the board's voice."""
from __future__ import annotations

import argparse
import codecs
import contextlib
import json
import os
import re
import select
import signal
import subprocess
import sys
import threading
import time

from . import __version__, baud as baudmod, crash, holders as holdersmod, i18n, names, ports as portsmod, serialio
from .i18n import _

PROG = "port-medium"
EXIT_OK, EXIT_ERR, EXIT_USAGE, EXIT_NOPORT, EXIT_BUSY = 0, 1, 2, 3, 4


# ---------------------------------------------------------------- looks

def _color_on(stream):
    return stream.isatty() and os.environ.get("NO_COLOR") is None


def paint(s, code, stream=None):
    stream = stream or sys.stdout
    return f"\033[{code}m{s}\033[0m" if _color_on(stream) else s


def dim(s, stream=None):
    return paint(s, "2", stream)


def bold(s, stream=None):
    return paint(s, "1", stream)


MARK = {"ok": ("✓", "32"), "warn": ("!", "33"), "bad": ("✗", "31")}


def say(msg="", stream=None):
    print(msg, file=stream or sys.stdout, flush=True)


def err(msg):
    say(msg, sys.stderr)


# ---------------------------------------------------------------- picking a port

def pick(world, arg):
    found = world.ports()
    try:
        return portsmod.resolve(arg, found, world.root)
    except portsmod.NotFound as e:
        if e.args[0] is None:
            err(_("no_spirits"))
            err(dim(_("no_spirits_hint"), sys.stderr))
        else:
            err(_("no_such_port", arg=e.args[0]))
            if found:
                err(dim(_("present_are", names=", ".join(p.name for p in found)), sys.stderr))
        raise SystemExit(EXIT_NOPORT)
    except portsmod.Ambiguous as e:
        err(_("which_one", n=len(e.ports)))
        for p in e.ports:
            err(f"  {p.name:<9} {dim(p.chip or p.driver or '', sys.stderr)}")
        raise SystemExit(EXIT_USAGE)


def describe(p, stream=None):
    bits = [_("builtin_uart") if p.kind == "uart" else (p.chip or p.driver or _("unknown_kind"))]
    if p.vid:
        bits.append(f"{p.vid}:{p.pid}")
    if p.kind == "usb":
        bits.append(_("serial_is", s=p.serial) if p.serial else _("no_serial"))
        if p.location:
            bits.append(f"usb {p.location}")
    return " · ".join(bits)


def holder_lines(hs, stream=None):
    out = []
    for h in hs:
        who = _("held_by" if h.sure else "maybe_held_by", comm=h.comm, pid=h.pid)
        out.append(paint(who, "33", stream) + " " + dim(_(holdersmod.hint_key(h)), stream))
    return out


# ---------------------------------------------------------------- list

def cmd_list(a, world):
    found = world.ports()
    if a.json:
        out = []
        for p in found:
            d = p.as_json()
            d["held_by"] = [h.as_json() for h in world.holders(p)]
            d["accessible"] = world.can_open(p)
            out.append(d)
        say(json.dumps(out, indent=2, ensure_ascii=False))
        return EXIT_OK
    if not found:
        say(_("no_spirits"))
        say(dim(_("no_spirits_hint")))
        return EXIT_OK
    say(_("n_spirits", n=len(found)) if len(found) > 1 else _("one_spirit"))
    for p in found:
        say()
        say(f"  {bold(p.name)}{' ' * max(1, 9 - len(p.name))}  {describe(p)}")
        pad = " " * 13
        label = " ".join(x for x in (p.manufacturer, p.product) if x)
        if label:
            say(pad + dim(f"“{label}”"))
        if p.boards:
            say(pad + _("probably", what=p.boards) + (dim(" · " + _("native_usb")) if p.native else ""))
        aliases = [ln for ln in p.links if not ln.startswith("/dev/serial/")]
        if aliases:
            say(pad + _("aka", names=", ".join(aliases)))
        hs = world.holders(p)
        if hs:
            for line in holder_lines(hs):
                say(pad + line)
        elif not world.can_open(p):
            say(pad + paint(_("no_access"), "31"))
        else:
            say(pad + paint(_("free"), "32"))
    return EXIT_OK


# ---------------------------------------------------------------- baud

def _bar(score, width=10):
    n = round(score * width)
    return "█" * n + "·" * (width - n)


def _sample(b):
    s = b.decode("utf-8", errors="replace")
    s = s.replace("\r", "").replace("\n", " ⏎ ").replace("\ufffd", "░")
    s = "".join(c if c.isprintable() else "░" for c in s)
    return s[:44]


def open_or_explain(world, p, baud=115200, exclusive=True):
    """An open port, or a sentence about why not and the exit code that goes with it."""
    try:
        return world.open(p, baud, exclusive)
    except serialio.Busy:
        err(_("busy", port=p.name))
    except PermissionError:
        err(_("no_access_long", port=p.name))
        raise SystemExit(EXIT_ERR)
    except OSError as e:
        err(_("open_failed", port=p.name, err=e.strerror or e))
        raise SystemExit(EXIT_ERR)
    for line in holder_lines(world.holders(p), sys.stderr):
        err("  " + line)
    err(dim(_("busy_free", port=p.name), sys.stderr))
    raise SystemExit(EXIT_BUSY)


def cmd_baud(a, world):
    p = pick(world, a.port)
    if p.native and not a.json:
        say(_("native_any_baud", port=p.name))
        return EXIT_OK
    ser = open_or_explain(world, p)
    out = sys.stderr if a.json else sys.stdout
    if not a.json:
        say(_("probing", port=p.name) + (dim("  " + _("with_reset"), out) if a.reset else ""), out)

    def show(t):
        if a.json:
            return
        bar = paint(_bar(t.score), "32" if t.score >= 0.85 else ("33" if t.score >= 0.5 else "2"), out)
        smp = dim(f"“{_sample(t.sample)}”", out) if t.nbytes else dim(_("silence"), out)
        say(f"  {t.baud:>8}  {bar}  {t.score:4.2f}  {smp}", out)

    try:
        v = baudmod.probe(ser, patience=a.patience, reset=a.reset, on_try=show)
    except serialio.Gone:
        err(_("left_mid_probe", port=p.name))
        return EXIT_NOPORT
    finally:
        ser.close()
    if a.json:
        say(json.dumps({"port": p.name, "baud": v.baud, "confident": v.confident, "silent": v.silent,
                        "tries": [{"baud": t.baud, "score": t.score, "bytes": t.nbytes} for t in v.tries]}, indent=2))
    elif v.silent:
        say(_("all_silent"))
        say(dim(_("all_silent_hint" if not a.reset else "all_silent_hint_reset")))
    elif v.confident:
        say(_("verdict", baud=bold(str(v.baud))))
        say(dim(_("verdict_next", port=p.name, baud=v.baud)))
    else:
        say(_("verdict_unsure", baud=v.baud))
    return EXIT_OK if v.confident else EXIT_ERR


# ---------------------------------------------------------------- listen

def _clean(text):
    return "".join(c for c in text if c >= " " or c in "\n\r\t\x1b")


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
LONGEST = 4096                  # a "line" that never ends is shown in pieces


class Printer:
    """The board's voice on stdout. Live, half lines included, unless it has to see a whole line to decide
    (--grep) or shares the screen with other boards (label)."""
    PAUSE = 1.0

    def __init__(self, stamps, hexmode, log, grep=None, decoder=None, label="", lock=None):
        self.stamps, self.hex, self.log, self.grep, self.crash = stamps, hexmode, log, grep, decoder
        self.dec = codecs.getincrementaldecoder("utf-8")("replace")
        self.at_start = True
        self.partial, self.began, self.heard = "", None, 0.0
        self.label, self.lock = label, lock or threading.Lock()         # one lock for everyone on the same stdout

    def note(self, msg):
        """The medium's own words, to stderr."""
        with self.lock:
            label = self.label if _color_on(sys.stderr) else _ANSI.sub("", self.label)
            err(label + msg.lstrip("\n") if label else msg)

    def __call__(self, data):
        if self.log:
            self.log.write(data)
            self.log.flush()
        if self.hex:
            for i in range(0, len(data), 16):
                chunk = data[i:i + 16]
                txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                with self.lock:
                    sys.stdout.write(f"{self.label}{chunk.hex(' '):<48}  {dim(txt)}\n")
        else:
            text = _clean(self.dec.decode(data))
            if self.crash:
                self.crash.hear(text)
            if self.grep or self.label:
                self._by_line(text)
            else:
                self._live(text)
        sys.stdout.flush()

    def _stamp(self, t):
        return dim(time.strftime("%H:%M:%S", time.localtime(t)) + f".{int(t % 1 * 1000):03d} ") if self.stamps else ""

    def _live(self, text):
        if self.stamps:
            out = []
            for ch in text.replace("\r\n", "\n").replace("\r", ""):
                if self.at_start:
                    out.append(self._stamp(time.time()))
                    self.at_start = False
                out.append(ch)
                if ch == "\n":
                    self.at_start = True
            text = "".join(out)
        elif text:
            self.at_start = text.endswith("\n")
        sys.stdout.write(text)

    def tick(self):
        """Between reads: say what the crash decoder found, but not in the middle of the board's sentence.
        And a labelled board that stopped mid-line, at a prompt say, has said all it's going to."""
        if self.label and self.partial and time.monotonic() - self.heard > self.PAUSE:
            self.flush()
        if self.crash:
            for text in self.crash.answers(now=self.at_start):
                title, *frames = text.split("\n")
                err(("" if self.at_start else "\n") + "\n".join([paint(title, "33", sys.stderr), *frames]))
                self.at_start = True

    def finish(self):
        self.flush()
        if self.crash:
            self.crash.finish()
            self.at_start = True
            self.tick()

    def _by_line(self, text):
        for piece in re.findall(r"[^\n]*\n|[^\n]+", text):
            if not self.partial:
                self.began = time.time()
            self.heard = time.monotonic()
            self.partial += piece
            if piece.endswith("\n") or len(self.partial) >= LONGEST:
                self.flush()

    def flush(self):
        """Whatever is still waiting for its newline."""
        line, self.partial = self.partial.strip("\r\n"), ""
        if self.grep and not (self.grep.search(_ANSI.sub("", line)) or self.crash and self.crash.cares(line)):
            return
        if line:
            if self.grep and "\x1b" not in line:              # the board's own colors win
                line = self.grep.sub(lambda m: paint(m[0], "1;31") if m[0] else "", line)
            with self.lock:
                sys.stdout.write(self._stamp(self.began) + self.label + line + "\n")
                sys.stdout.flush()


EOLS = {"lf": "\n", "crlf": "\r\n", "cr": "\r", "none": ""}


class Typed:
    """Lines from stdin, one at a time, without waiting. Reads the fd itself: sys.stdin.readline() keeps
    the rest of a burst in its own buffer, where select() can't see it."""
    def __init__(self, fd):
        self.fd, self.buf, self.open = fd, b"", True

    def line(self):
        if self.open and b"\n" not in self.buf and select.select([self.fd], [], [], 0)[0]:
            data = os.read(self.fd, 4096)
            self.open = bool(data)
            self.buf += data
        if b"\n" not in self.buf and (self.open or not self.buf):
            return None
        line, _nl, self.buf = self.buf.partition(b"\n")
        return line.rstrip(b"\r")


def _wait_for_return(world, port, left=True, meanwhile=lambda: None):
    while True:
        if port.kind == "other":                 # not in /sys, so it's looked up by its path
            back = world.again(port, left)
        else:
            back = next((p for p in world.ports() if p.identity == port.identity), None)
        if back:
            return back
        meanwhile()
        world.sleep(0.3)


_BOOTING = re.compile(rb"ESP-ROM:|rst:0x|\bets [A-Z][a-z]{2} ")      # how an esp's boot log begins


def _come_back(world, p, rate, a, show, flashed=False):
    """Wait for the board (same serial number, or same socket), reopen it, and reboot it if asked,
    unless its boot log is already coming in: a flasher's own hard reset is often caught live."""
    back = _wait_for_return(world, p, left=not flashed, meanwhile=show.tick)
    for _try in range(40):                   # udev needs a moment for permissions, a flasher to let go
        try:
            ser = world.open(back, rate, exclusive=False)
            break
        except (OSError, serialio.Busy):
            world.sleep(0.25)
    else:
        show.note(_("open_failed", port=back.name, err="?"))
        return None, back
    show.note(paint(_("returned", port=back.name), "32", sys.stderr))
    try:
        heard = ser.read_for(0.5)
    except serialio.Gone:
        heard = b""
    # after a flash, the usb chip may hand over what it heard at the flasher's speed. that's noise, not the board
    if heard and (not flashed or a.hex or baudmod.score(heard) >= 0.85):
        show(heard)
    if a.reset:
        if not _BOOTING.search(heard):       # it booted before we got here; ask for the boot log again
            if not show.at_start:
                show.note("")
                show.at_start = True
            show.note(dim(_("reset_again"), sys.stderr))
            ser.reset()
    elif flashed:
        show.note(dim(_("flashed_hint"), sys.stderr))
    return ser, back


def cmd_listen(a, world):
    if a.grep and a.hex:
        err(_("grep_hex"))
        return EXIT_USAGE
    if a.elf and a.hex:
        err(_("elf_hex"))
        return EXIT_USAGE
    try:
        decoder = crash.Decoder(a.elf) if a.elf else None
    except crash.BadElf as e:
        err(str(e))
        return EXIT_ERR
    chosen = {}                                 # port name -> (port, what to call it)
    for arg in a.port or [None]:
        p = pick(world, arg)
        chosen.setdefault(p.name, (p, os.path.basename(arg or p.name)))
    many = len(chosen) > 1
    if many and a.elf:
        err(_("elf_many"))
        return EXIT_USAGE
    lock, width = threading.Lock(), max(len(name) for _p, name in chosen.values())
    seats = []
    try:
        for n, (p, name) in enumerate(chosen.values()):
            # following: no exclusive lock, so a flasher can open the port; we step aside when we see it
            ser = open_or_explain(world, p, a.baud or 115200, exclusive=not a.follow)
            seats.append((p, ser, None))
            log = _open_log(a.log, name if many else None) if a.log else None
            label = paint(f"{name:<{width}}", LABEL_COLORS[n % len(LABEL_COLORS)]) + " " if many else ""
            seats[-1] = (p, ser, Printer(a.time, a.hex, log, a.grep, decoder, label, lock))
    except SystemExit:
        for _p, ser, show in seats:
            ser.close()
            if show and show.log:
                show.log.close()
        raise
    if many:
        return _listen_to_all(a, world, seats)
    p, ser, show = seats[0]
    typed = None if a.no_input or sys.stdin is None or sys.stdin.closed else Typed(sys.stdin.fileno())
    try:
        return _listen_to(a, world, p, ser, show, typed)
    except KeyboardInterrupt:
        err("\n" + dim(_("seance_over"), sys.stderr))
        return EXIT_OK


LABEL_COLORS = ("36", "35", "33", "32", "34")


def _open_log(path, name):
    """run.log, or run.esp-cam.log when several boards are talking: raw bytes don't mix."""
    if name:
        root, ext = os.path.splitext(path)
        path = f"{root}.{name}{ext}"
    try:
        return open(path, "ab")
    except OSError as e:
        err(_("log_failed", path=path, err=e.strerror or e))
        raise SystemExit(EXIT_ERR)


class Interruptible:
    """The world, as seen from a thread: ctrl+c only reaches the main one, so the others look for it here."""
    def __init__(self, world, stop):
        self._world, self._stop = world, stop

    def __getattr__(self, name):
        return getattr(self._world, name)

    def check(self, *_args):
        if self._stop.is_set():
            raise KeyboardInterrupt

    def sleep(self, s):
        self._world.sleep(s)
        self.check()


def _listen_to_all(a, world, seats):
    """One thread per board. It's over when the last one leaves, or at ctrl+c."""
    stop, codes, broken = threading.Event(), [EXIT_OK] * len(seats), []

    def run(n, p, ser, show):
        try:
            codes[n] = _listen_to(a, Interruptible(world, stop), p, ser, show, None)
        except KeyboardInterrupt:
            pass
        except BaseException as e:               # `| head` closed the pipe, say: everyone stops, main() explains
            broken.append(e)
            stop.set()

    threads = [threading.Thread(target=run, args=(n, *seat), daemon=True) for n, seat in enumerate(seats)]
    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        stop.set()
        for t in threads:
            t.join()
        codes = [EXIT_OK]
    if broken:
        raise broken[0]
    err("\n" + dim(_("seance_over"), sys.stderr))
    return next((c for c in codes if c), EXIT_OK)


def _listen_to(a, world, p, ser, show, typed):
    """One board, until it leaves for good (an exit code) or ctrl+c (KeyboardInterrupt)."""
    note, rate, eol = show.note, a.baud, EOLS[a.eol].encode()
    check = getattr(world, "check", None)
    try:
        if not rate:
            rate = 115200
            if not p.native:
                note(dim(_("finding_baud", port=p.name), sys.stderr))
                try:
                    v = baudmod.probe(ser, candidates=baudmod.CANDIDATES[:9], patience=0.8, on_try=check)
                except serialio.Gone:
                    note(_("left", port=p.name))
                    return EXIT_NOPORT
                if v.confident:
                    rate = v.baud
                else:
                    note(dim(_("baud_fallback"), sys.stderr))
                ser.set_baud(rate)
        keys = "  " + dim(_("listen_keys"), sys.stderr) if not show.label else ""
        note(_("listening", port=p.name, what=p.chip or p.driver or _("unknown_kind"), baud=rate) + keys)
        if p.native:
            note(dim(_("native_any_baud", port=p.name), sys.stderr))
        if a.reset:
            with contextlib.suppress(serialio.Gone):     # if it's gone, the first read will say so
                ser.read_for(0.15)                       # what the usb chip saved up while nobody listened: old news
            ser.reset()
        started = time.monotonic()
        next_look = 0.0
        while True:
            if check:
                check()
            if world.listen_limit and time.monotonic() - started > world.listen_limit:
                raise KeyboardInterrupt
            try:
                data = ser.read(0.1)
                if data:
                    show(data)
                show.tick()
                line = typed.line() if typed else None
                if line is not None:
                    ser.write(line + eol)
            except serialio.Gone:
                ser.close()
                show.flush()
                show.at_start = True
                note("\n" + paint(_("left", port=p.name), "33", sys.stderr))
                if not a.follow:
                    return EXIT_NOPORT
                if p.dev.startswith("/dev/pts/"):
                    note(dim(_("pty_gone"), sys.stderr))
                    return EXIT_NOPORT
                note(dim(_("waiting_return"), sys.stderr))
                ser, p = _come_back(world, p, rate, a, show)
                if not ser:
                    return EXIT_ERR
                continue
            if a.follow and time.monotonic() >= next_look:
                next_look = time.monotonic() + 0.25
                fl = world.flashers(p)
                if fl:
                    ser.close()
                    f = fl[0]
                    note("\n" + paint(_("step_aside", comm=f.name or f.comm, pid=f.pid, port=p.name), "35", sys.stderr))
                    show.at_start = True
                    while world.flashers(p):
                        show.tick()
                        world.sleep(0.3)
                    note(dim(_("flasher_done"), sys.stderr))
                    ser, p = _come_back(world, p, rate, a, show, flashed=True)
                    if not ser:
                        return EXIT_ERR
    finally:
        show.finish()
        if ser:
            ser.close()
        if show.log:
            show.log.close()


# ---------------------------------------------------------------- name

def _present(world, alias, found):
    return any(f"/dev/{alias}" in p.links for p in found)


def cmd_name(a, world):
    entries = world.read_names()
    found = world.ports()
    if a.forget:
        if a.forget not in entries:
            err(_("name_unknown", alias=a.forget))
            return EXIT_ERR
        rest = {k: v for k, v in entries.items() if k != a.forget}
        say(_("forget_confirm", alias=a.forget))
        if not _confirm(a):
            say(_("cancelled"))
            return EXIT_OK
        if world.demo:
            say(_("demo_nothing"))
        elif not world.write_names(names.render(rest)):
            err(_("write_failed"))
            return EXIT_ERR
        say(_("forgotten", alias=a.forget))
        return EXIT_OK
    if not a.args:
        if not entries:
            say(_("no_names"))
            say(dim(_("no_names_hint")))
            return EXIT_OK
        for alias, (comment, _line) in entries.items():
            here = _present(world, alias, found)
            what = comment.split("=", 1)[1].strip() if "=" in comment else ""
            mark = paint("●", "32") if here else dim("○")
            say(f"  {mark} /dev/{bold(alias)}{' ' * max(1, 20 - len(alias))} {dim(what)}")
            if not here:
                say(" " * 6 + dim(_("not_here_now")))
        say(dim(_("names_file", path=world.rules_path)))
        return EXIT_OK
    if len(a.args) > 2:
        err(_("name_usage"))
        return EXIT_USAGE
    port_arg, alias = (None, a.args[0]) if len(a.args) == 1 else a.args
    p = pick(world, port_arg)
    try:
        names.check_alias(alias, world.root, entries)
    except names.BadAlias as e:
        err(_("alias_" + e.args[0], alias=alias))
        return EXIT_USAGE
    if p.kind != "usb":
        err(_("name_not_usb", port=p.name))
        return EXIT_ERR
    try:
        rule = names.make_rule(p, world.props(p), alias)
    except names.NoAnchor:
        err(_("no_anchor", port=p.name))
        return EXIT_ERR
    say(_("name_will", port=p.name, alias=bold(alias)))
    say(dim("  " + rule.line))
    if rule.by_socket:
        say(paint(_("by_socket"), "33"))
    if alias in entries:
        say(dim(_("name_replaces", alias=alias)))
    if a.dry_run:
        return EXIT_OK
    if not _confirm(a):
        say(_("cancelled"))
        return EXIT_OK
    text = names.render(names.with_rule(entries, rule, p))
    if world.demo:
        say(_("demo_nothing"))
        return EXIT_OK
    if os.geteuid() != 0:
        say(dim(_("needs_sudo")))
    if not world.write_names(text):
        err(_("write_failed"))
        return EXIT_ERR
    for _try in range(15):
        if os.path.lexists(f"/dev/{alias}"):
            say(paint(_("named", alias=alias), "32"))
            return EXIT_OK
        world.sleep(0.2)
    say(_("named_later", alias=alias))
    return EXIT_OK


def _confirm(a):
    if a.yes:
        return True
    if not sys.stdin.isatty():
        err(_("need_yes"))
        return False
    ans = input(_("proceed") + " " + _("yn") + " ").strip().lower()
    return ans in _("yes_answers").split(",")


# ---------------------------------------------------------------- free

def cmd_free(a, world):
    p = pick(world, a.port)
    hs = world.holders(p)
    if not hs:
        say(_("nobody_holds", port=p.name))
        if os.geteuid() != 0:
            say(dim(_("nobody_holds_hint")))
        return EXIT_OK
    for line in holder_lines(hs):
        say("  " + line)
    mine = [h for h in hs if h.sure]
    if not mine:
        return EXIT_BUSY
    say(_("free_confirm", n=len(mine), pids=", ".join(str(h.pid) for h in mine)))
    if not _confirm(a):
        say(_("cancelled"))
        return EXIT_OK
    for h in mine:
        try:
            world.kill(h.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            err(_("kill_denied", pid=h.pid, comm=h.comm))
    if world.demo:
        say(_("demo_nothing"))
        return EXIT_OK
    for _try in range(20):
        world.sleep(0.1)
        if not [h for h in world.holders(p) if h.sure]:
            say(paint(_("freed", port=p.name), "32"))
            return EXIT_OK
    err(_("still_held", port=p.name))
    return EXIT_BUSY


# ---------------------------------------------------------------- watch

class Errands:
    """--exec: a command for every board that arrives, once udev has finished dressing it."""
    PATIENCE = 3.0              # seconds to wait for permissions before running it anyway

    def __init__(self, cmd, world, out):
        self.cmd, self.world, self.out = cmd, world, out
        self.waiting, self.running = {}, []

    def tick(self, now):
        """Called with every look, before the new arrivals are added: a board gets at least one look to settle."""
        for k, deadline in list(self.waiting.items()):
            if k not in now:
                del self.waiting[k]                   # left before we got to it
            elif self.world.can_open(now[k]) or time.monotonic() > deadline:
                del self.waiting[k]
                self.run(now[k])
        for job in list(self.running):
            if job.poll() is not None:
                self.running.remove(job)
                if job.returncode:
                    err(paint(_("exec_failed", cmd=self.cmd, code=job.returncode), "31", sys.stderr))

    def add(self, k):
        self.waiting[k] = time.monotonic() + self.PATIENCE

    def run(self, p):
        say(dim(_("exec_run", cmd=self.cmd), self.out), self.out)
        if self.world.demo:
            say(_("demo_nothing"), self.out)
            return
        aliases = [ln for ln in p.links if not ln.startswith("/dev/serial/")]
        # through the environment, never pasted into the command: a usb device picks its own serial number
        env = dict(os.environ, PM_DEV=p.dev, PM_PORT=p.name, PM_NAME=os.path.basename(aliases[0]) if aliases else "",
                   PM_USB_ID=f"{p.vid}:{p.pid}" if p.vid else "", PM_SERIAL=p.serial or "", PM_CHIP=p.chip or "")
        self.running.append(subprocess.Popen(self.cmd, shell=True, env=env, stdin=subprocess.DEVNULL,
                                             stdout=2 if self.out is sys.stderr else None))


def cmd_watch(a, world):
    frames = iter(world.watch_frames()) if world.demo else None

    def current():
        if frames is None:
            return world.ports()
        try:
            return next(frames)
        except StopIteration:
            raise KeyboardInterrupt

    def line(p):
        return f"{p.name:<9} {describe(p)}" + (dim("  " + _("probably", what=p.boards)) if p.boards else "")

    def stamp():
        return dim(time.strftime("%H:%M:%S"))

    def tell(event, p, text):
        if a.json:
            when = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            say(json.dumps({"event": event, "time": when, **p.as_json()}, ensure_ascii=False))
        else:
            say(f"{stamp()}   {text}")

    errands = Errands(a.exec, world, sys.stderr if a.json else sys.stdout) if a.exec else None
    try:
        seen = {(p.name, p.identity): p for p in current()}
        for p in seen.values():
            tell("present", p, f"{dim('·')} {line(p)}")
        if not a.json:
            say(dim(_("watching")))
        while True:
            world.sleep(0.8 if world.demo else 0.4)
            now = {(p.name, p.identity): p for p in current()}
            if errands:
                errands.tick(now)
            for k in now.keys() - seen.keys():
                tell("arrived", now[k], f"{paint('+', '32')} {_('arrived')} {line(now[k])}")
                if errands:
                    errands.add(k)
                for al in [] if a.json else [ln for ln in now[k].links if not ln.startswith("/dev/serial/")]:
                    say(" " * 14 + _("aka", names=al))
            for k in seen.keys() - now.keys():
                tell("left", seen[k], f"{paint('-', '31')} {_('departed')} {seen[k].name}")
            seen = now
    except KeyboardInterrupt:
        if not world.demo and not a.json:
            say()
        return EXIT_OK


# ---------------------------------------------------------------- doctor

def cmd_doctor(a, world):
    from . import doctor
    found = world.ports()
    findings, events = doctor.run_all(found, world)
    if a.json:
        say(json.dumps({"findings": [{"level": lv, "id": k, "text": _(k, **kw)} for lv, k, kw in findings],
                        "kernel": events, "ports": [p.name for p in found]}, indent=2, ensure_ascii=False))
        return EXIT_ERR if any(lv == "bad" for lv, _k, _kw in findings) else EXIT_OK
    say(bold(_("doctor_title")))
    say()
    for lv, k, kw in findings:
        sym, col = MARK[lv]
        text = _(k, **kw).split("\n")
        say(f"  {paint(sym, col)} {text[0]}")
        for more in text[1:]:
            say("    " + dim(more))
    if found:
        say(f"  {paint('✓', '32')} " + _("doctor_ports", n=len(found), names=", ".join(p.name for p in found)))
    if events:
        say()
        say(_("kernel_says"))
        for e in events:
            say("  " + dim(e))
    return EXIT_ERR if any(lv == "bad" for lv, _k, _kw in findings) else EXIT_OK


# ---------------------------------------------------------------- parser

def baud_rate(s):
    n = int(s)
    if not 0 < n < 2 ** 32:
        raise ValueError(s)
    return n


def regex(s):
    try:
        return re.compile(s)
    except re.error as e:
        raise ValueError(s) from e


class _Help(argparse.RawDescriptionHelpFormatter):
    pass


def build_parser():
    table = i18n.ARGPARSE_TR if i18n.lang() == "tr" else {}
    argparse._ = lambda s: table.get(s, s)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--lang", choices=i18n.LANGS, default=argparse.SUPPRESS, help=_("h_lang"))
    common.add_argument("--demo", action="store_true", default=argparse.SUPPRESS, help=_("h_demo"))
    ap = argparse.ArgumentParser(prog=PROG, description=_("app_desc"), parents=[common],
                                 epilog=_("help_epilog"), formatter_class=_Help)
    ap.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    sub = ap.add_subparsers(dest="cmd", metavar="COMMAND")

    def cmd(name, key, **kw):
        return sub.add_parser(name, parents=[common], help=_(key), description=_(key), formatter_class=_Help, **kw)

    s = cmd("list", "c_list", aliases=["ls"])
    s.add_argument("--json", action="store_true", help=_("h_json"))
    s = cmd("listen", "c_listen", aliases=["monitor"])
    s.add_argument("port", nargs="*", help=_("h_ports"))
    s.add_argument("-b", "--baud", type=baud_rate, help=_("h_baud"))
    s.add_argument("--reset", action="store_true", help=_("h_reset"))
    s.add_argument("-t", "--time", action="store_true", help=_("h_time"))
    s.add_argument("--hex", action="store_true", help=_("h_hex"))
    s.add_argument("-g", "--grep", metavar="REGEX", type=regex, help=_("h_grep"))
    s.add_argument("--elf", metavar="FILE", help=_("h_elf"))
    s.add_argument("--log", metavar="FILE", help=_("h_log"))
    s.add_argument("-f", "--follow", action="store_true", help=_("h_follow"))
    s.add_argument("--eol", choices=list(EOLS), default="lf", help=_("h_eol"))
    s.add_argument("--no-input", action="store_true", help=_("h_noinput"))
    s = cmd("baud", "c_baud")
    s.add_argument("port", nargs="?", help=_("h_port"))
    s.add_argument("--reset", action="store_true", help=_("h_reset"))
    s.add_argument("--patience", type=float, default=1.2, metavar="SEC", help=_("h_patience"))
    s.add_argument("--json", action="store_true", help=_("h_json"))
    s = cmd("name", "c_name")
    s.add_argument("args", nargs="*", metavar="[PORT] NAME", help=_("h_name_args"))
    s.add_argument("--forget", metavar="NAME", help=_("h_forget"))
    s.add_argument("--dry-run", action="store_true", help=_("h_dry"))
    s.add_argument("-y", "--yes", action="store_true", help=_("h_yes"))
    s = cmd("free", "c_free")
    s.add_argument("port", nargs="?", help=_("h_port"))
    s.add_argument("-y", "--yes", action="store_true", help=_("h_yes"))
    s = cmd("watch", "c_watch")
    s.add_argument("--json", action="store_true", help=_("h_json_lines"))
    s.add_argument("--exec", metavar="COMMAND", help=_("h_exec"))
    s = cmd("doctor", "c_doctor")
    s.add_argument("--json", action="store_true", help=_("h_json"))
    return ap


COMMANDS = {"list": cmd_list, "ls": cmd_list, "listen": cmd_listen, "monitor": cmd_listen, "baud": cmd_baud,
            "name": cmd_name, "free": cmd_free, "watch": cmd_watch, "doctor": cmd_doctor}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    lang = None
    for i, x in enumerate(argv):
        if x == "--lang" and i + 1 < len(argv):
            lang = argv[i + 1]
        elif x.startswith("--lang="):
            lang = x.split("=", 1)[1]
    i18n.set_lang(lang)
    a = build_parser().parse_args(argv)
    if not a.cmd:
        a = build_parser().parse_args(argv + ["list"])
    if getattr(a, "demo", False):
        from .demo import DemoWorld
        world = DemoWorld()
    else:
        from .world import World
        world = World()
    try:
        return COMMANDS[a.cmd](a, world)
    except SystemExit as e:
        return e.code
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return EXIT_OK

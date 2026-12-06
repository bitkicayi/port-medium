"""Guessing the baud rate by listening at each one and asking: does this look like words?

At the wrong speed, text turns into 0x00, 0x80, 0xf0 and friends: mostly unprintable, and
the few printable bits are punctuation soup. At the right speed it's letters, digits, spaces
and newlines. That difference is the whole trick.
"""
from __future__ import annotations

from dataclasses import dataclass

# most likely first: if the first one is clearly right, we stop early
CANDIDATES = [115200, 9600, 74880, 57600, 38400, 19200, 230400, 460800, 921600,
              4800, 250000, 500000, 1000000, 2000000]


def score(data: bytes) -> float:
    """0.0 (noise) .. 1.0 (prose)."""
    if not data:
        return 0.0
    text = data.decode("utf-8", errors="replace")
    total = len(text)
    good = sum(1 for c in text if (c.isprintable() and c != "�") or c in "\r\n\t\x1b")
    wordy = sum(1 for c in text if c.isalnum() or c in " \r\n\t.,:;=-_/()[]%+")
    printable = good / total
    words = wordy / total
    s = printable * min(1.0, words / 0.6)
    if "\n" not in text and total > 64:
        s *= 0.9                                 # long text with no line at all is suspicious
    return round(s, 3)


@dataclass
class Try:
    baud: int
    score: float
    nbytes: int
    sample: bytes


@dataclass
class Verdict:
    baud: int | None
    confident: bool
    silent: bool
    tries: list[Try]


def probe(ser, candidates=None, patience: float = 1.2, reset: bool = False, on_try=None,
          min_bytes: int = 12) -> Verdict:
    candidates = candidates or CANDIDATES
    tries = []
    for b in candidates:
        try:
            ser.set_baud(b)
        except Exception:
            continue
        ser.flush_input()
        if reset:
            ser.reset()
        data = ser.read_for(patience)
        t = Try(b, score(data), len(data), data[:120])
        tries.append(t)
        if on_try:
            on_try(t)
        if t.score >= 0.97 and t.nbytes >= min_bytes * 2:
            break
    heard = [t for t in tries if t.nbytes]
    if not heard:
        return Verdict(None, False, True, tries)
    best = max(heard, key=lambda t: (t.score, t.nbytes))
    confident = best.score >= 0.85 and best.nbytes >= min_bytes
    return Verdict(best.baud, confident, False, tries)

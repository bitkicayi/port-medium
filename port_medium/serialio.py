"""A serial port with the standard library only: os.open, termios, and termios2 for any baud.

termios only knows the classic speeds; esp8266 boot logs are 74880, which is not one of them.
termios2 (TCGETS2/TCSETS2 with BOTHER) takes any number. Where that ioctl doesn't exist
(a few unusual architectures) we fall back to the classic speeds.
"""
from __future__ import annotations

import errno
import fcntl
import os
import select
import struct
import termios
import time

TCGETS2 = 0x802C542A
TCSETS2 = 0x402C542B
BOTHER = 0o010000
CBAUD = 0o010017
_T2 = 44                        # sizeof(struct termios2)


class Gone(Exception):
    """The board left: unplugged, reset into a different usb identity, or the cable gave up."""


class Busy(Exception):
    pass


class Unsupported(OSError):
    pass


class Serial:
    def __init__(self, dev: str, baud: int = 115200, exclusive: bool = True):
        try:
            self.fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except OSError as e:
            if e.errno == errno.EBUSY:
                raise Busy(dev) from e
            raise
        self.dev = dev
        try:
            if exclusive:
                fcntl.ioctl(self.fd, termios.TIOCEXCL)
            a = termios.tcgetattr(self.fd)
            a[0] = 0                                                  # iflag: no translation
            a[1] = 0                                                  # oflag: raw out
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL       # 8n1, ignore modem lines
            a[3] = 0                                                  # lflag: no echo, no canon
            a[6][termios.VMIN] = 0
            a[6][termios.VTIME] = 0
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            self.set_baud(baud)
        except termios.error as e:                    # not an OSError, though it looks like one
            os.close(self.fd)
            raise OSError(*e.args) from e
        except Exception:
            os.close(self.fd)
            raise

    def set_baud(self, baud: int):
        try:
            buf = bytearray(_T2)
            fcntl.ioctl(self.fd, TCGETS2, buf)
            cflag = struct.unpack_from("I", buf, 8)[0]
            cflag &= ~(CBAUD | (CBAUD << 16))
            cflag |= BOTHER
            struct.pack_into("I", buf, 8, cflag)
            struct.pack_into("II", buf, 36, baud, baud)
            fcntl.ioctl(self.fd, TCSETS2, buf)
        except OSError:
            const = getattr(termios, f"B{baud}", None)
            if const is None:
                raise Unsupported(errno.EINVAL, f"{baud} baud: {os.strerror(errno.EINVAL)}")
            a = termios.tcgetattr(self.fd)
            a[4] = a[5] = const
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
        self.baud = baud

    def flush_input(self):
        try:
            termios.tcflush(self.fd, termios.TCIFLUSH)
        except termios.error:
            pass

    def read(self, timeout: float) -> bytes:
        """Whatever arrives within timeout. b'' means silence; Gone means nobody's there anymore."""
        try:
            r, _, _ = select.select([self.fd], [], [], timeout)
        except InterruptedError:
            return b""
        if not r:
            return b""
        try:
            data = os.read(self.fd, 4096)
        except BlockingIOError:
            return b""
        except OSError as e:
            raise Gone(self.dev) from e
        if not data:
            raise Gone(self.dev)
        return data

    def read_for(self, seconds: float, limit: int = 8192) -> bytes:
        end = time.monotonic() + seconds
        buf = bytearray()
        while len(buf) < limit:
            left = end - time.monotonic()
            if left <= 0:
                break
            buf += self.read(min(left, 0.1))
        return bytes(buf)

    def write(self, data: bytes):
        view = memoryview(data)
        while view:
            try:
                n = os.write(self.fd, view)
            except BlockingIOError:
                select.select([], [self.fd], [], 1)
                continue
            except OSError as e:
                raise Gone(self.dev) from e
            view = view[n:]

    def _line(self, bit: int, on: bool):
        try:
            fcntl.ioctl(self.fd, termios.TIOCMBIS if on else termios.TIOCMBIC, struct.pack("I", bit))
        except OSError:
            pass                                    # ptys and some adapters have no modem lines

    def reset(self):
        """The esptool dance, which also resets arduinos: EN low via RTS, then DTR back up.
        Boards without auto-reset wiring simply ignore it."""
        self._line(termios.TIOCM_DTR, False)
        self._line(termios.TIOCM_RTS, True)
        time.sleep(0.1)
        self._line(termios.TIOCM_RTS, False)
        time.sleep(0.05)
        self._line(termios.TIOCM_DTR, True)

    def close(self):
        """Safe to call twice: the fd number may already belong to someone else by then."""
        fd, self.fd = self.fd, None
        if fd is None:
            return
        try:
            fcntl.ioctl(fd, termios.TIOCNXCL)         # exclusivity outlives us if someone else has it open
        except OSError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

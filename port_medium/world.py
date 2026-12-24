"""The outside world, behind one door, so --demo and the tests can swap in a fake one."""
from __future__ import annotations

import os
import time

from . import doctor, holders, names, ports, serialio


class World:
    demo = False
    root = "/"
    rules_path = names.RULES
    listen_limit = None         # seconds; the demo séance ends by itself

    def ports(self):
        return ports.scan(self.root)

    def again(self, port, left=True):
        return ports.again(port, left, self.root)

    def holders(self, port):
        return holders.find(port.dev, self.root)

    def props(self, port):
        return ports.udev_props(port.dev)

    def open(self, port, baud=115200, exclusive=True):
        return serialio.Serial(port.dev, baud, exclusive)

    def flashers(self, port):
        return holders.flashers(port, self.root)

    def can_open(self, port):
        return os.access(port.dev, os.R_OK | os.W_OK)

    def dialout(self):
        return doctor.check_dialout()

    def brltty(self):
        return doctor.check_brltty(self.root)

    def modemmanager(self):
        return doctor.check_modemmanager(self.root)

    def kernel_log(self):
        if not hasattr(self, "_klog"):
            self._klog = doctor.kernel_log()
        return self._klog

    def read_names(self):
        return names.read(self.rules_path)

    def write_names(self, text):
        return names.write(text, self.rules_path)

    def sleep(self, s):
        time.sleep(s)

    def kill(self, pid, sig):
        os.kill(pid, sig)

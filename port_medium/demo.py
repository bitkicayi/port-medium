"""A made-up desk with four boards on it, for --demo, the readme gif and the tests.
Nothing here touches real hardware or writes a file."""
from __future__ import annotations

import random
import time

from . import serialio
from .holders import Holder
from .ports import Port
from .world import World


def _ports():
    return [
        Port("ttyUSB0", "/dev/ttyUSB0", "usb", "cp210x", "10c4", "ea60", "Silicon Labs",
             "CP2102 USB to UART Bridge Controller", "0001", "1-1.2", 0,
             ["/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
              "/dev/ball-balancer"],
             "cp2102", "esp32 devkit, nodemcu, esp32-cam-mb", False),
        Port("ttyUSB1", "/dev/ttyUSB1", "usb", "ch341", "1a86", "7523", None, "USB Serial", None,
             "1-1.3", 0, ["/dev/serial/by-path/pci-0000:00:14.0-usb-0:1.3:1.0-port0"],
             "ch340", "arduino nano/uno clone, esp32-cam-mb, wemos d1 mini", False),
        Port("ttyACM0", "/dev/ttyACM0", "usb", "cdc_acm", "303a", "1001", "Espressif",
             "USB JTAG/serial debug unit", "F4:12:FA:43:B1:08", "1-1.4", 0,
             ["/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_F4:12:FA:43:B1:08-if00",
              "/dev/selfright"],
             "esp usb-serial/jtag", "esp32-s3, esp32-c3 or esp32-c6 (native usb)", True),
        Port("ttyACM1", "/dev/ttyACM1", "usb", "cdc_acm", "1209", "0d32", "ODrive Robotics",
             "ODrive 3.6 CDC Interface", "2061377F5753", "3-2", 0,
             ["/dev/serial/by-id/usb-ODrive_Robotics_ODrive_3.6_CDC_Interface_2061377F5753-if00"],
             "odrive", "odrive v3", True),
    ]


# what each board says, and at which speed it says it
_VOICE = {
    "ttyUSB0": (115200, ["ets Jul 29 2019 12:21:46", "", "rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
                         "I (312) balancer: mpu6050 ok", "I (318) balancer: pid kp=2.40 ki=0.05 kd=0.80"],
                ["angle=+1.82 out=-14 ball_x=112", "angle=+0.97 out=-6 ball_x=118", "angle=-0.12 out=+1 ball_x=121",
                 "angle=-0.40 out=+4 ball_x=120", "angle=+0.05 out=0 ball_x=120"]),
    "ttyUSB1": (9600, ["hc-sr04 ready"], ["distance: 23 cm", "distance: 22 cm", "distance: 24 cm"]),
    "ttyACM0": (115200, ["ESP-ROM:esp32s3-20210327", "I (401) selfright: imu calibrated"],
                ["roll=-87.2 state=LYING", "roll=-41.0 state=PUSHING", "roll=-3.1 state=UPRIGHT"]),
    "ttyACM1": (115200, [], []),
}


class DemoSerial:
    def __init__(self, port, baud):
        self.port = port
        self.true_baud, self.boot, self.loop = _VOICE[port.name]
        self.baud = baud
        self.rng = random.Random(port.name)
        self.pending = bytearray()
        self.i = 0
        self.fd = None

    def set_baud(self, baud):
        self.baud = baud

    def flush_input(self):
        self.pending.clear()

    def reset(self):
        self.pending += ("\r\n".join(self.boot) + "\r\n").encode()

    def _speak(self) -> bytes:
        if not self.loop:
            return b""
        line = self.loop[self.i % len(self.loop)]
        self.i += 1
        return (line + "\r\n").encode()

    def _hear(self, data: bytes) -> bytes:
        if self.baud == self.true_baud or self.port.native:
            return data
        junk = [0x00, 0x80, 0xf0, 0xfe, 0xff, 0xe0, 0x78, 0xf8, 0x1c, 0x86]
        ratio = min(self.baud / self.true_baud, 3) / 2       # too fast: more bytes of nonsense; too slow: fewer
        return bytes(self.rng.choice(junk) for _ in range(max(1, int(len(data) * ratio))))

    def read(self, timeout):
        time.sleep(min(timeout, 0.25))
        data = bytes(self.pending) or self._speak()
        self.pending.clear()
        return self._hear(data)

    def read_for(self, seconds, limit=8192):
        out = bytearray()
        end = time.monotonic() + seconds
        while time.monotonic() < end and len(out) < limit:
            out += self.read(end - time.monotonic())
        return bytes(out)

    def write(self, data):
        if b"hello" in data.lower():
            self.pending += b"hello. who's there?\r\n"

    def close(self):
        pass


class DemoWorld(World):
    demo = True
    listen_limit = 3.0

    def __init__(self):
        self._ports = _ports()
        self._watch = 0

    def ports(self):
        return list(self._ports)

    def holders(self, port):
        if port.name == "ttyACM1":
            return [Holder(1187, "python3", "python3 /home/you/odrive-env/bin/odrivetool", True),
                    Holder(4242, "screen", "screen /dev/ttyACM1 115200", True)]
        return []

    def props(self, port):
        p = {"ID_VENDOR_ID": port.vid, "ID_MODEL_ID": port.pid, "ID_USB_INTERFACE_NUM": "00",
             "ID_PATH": f"pci-0000:00:14.0-usb-0:{port.location.split('-', 1)[1]}:1.0"}
        if port.serial:
            p["ID_SERIAL_SHORT"] = port.serial
        return p

    def flashers(self, port):
        return []

    def open(self, port, baud=115200, exclusive=True):
        if self.holders(port):
            raise serialio.Busy(port.dev)
        return DemoSerial(port, baud)

    def can_open(self, port):
        return True

    def dialout(self):
        return ("ok", "dr_dialout_ok", {})

    def brltty(self):
        return ("warn", "dr_brltty", {})

    def modemmanager(self):
        return ("warn", "dr_mm", {})

    def kernel_log(self):
        return [
            "usb 1-1.3: new full-speed USB device number 7 using xhci_hcd",
            "usb 1-1.3: usbfs: interface 0 claimed by ch341 while 'brltty' sets config #1",
            "ch341-uart ttyUSB1: ch341-uart converter now disconnected from ttyUSB1",
            "usb 1-1.3: new full-speed USB device number 8 using xhci_hcd",
            "ch341-uart converter now attached to ttyUSB1",
            "cp210x converter now attached to ttyUSB0",
        ]

    def read_names(self):
        return {"ball-balancer": ("# port-medium: ball-balancer = Silicon Labs CP2102 (10c4:ea60, 2026-11-30)",
                                  'SUBSYSTEM=="tty", ENV{ID_VENDOR_ID}=="10c4", ENV{ID_MODEL_ID}=="ea60", '
                                  'ENV{ID_PATH}=="pci-0000:00:14.0-usb-0:1.2:1.0", SYMLINK+="ball-balancer"'),
                "selfright": ("# port-medium: selfright = Espressif USB JTAG/serial debug unit (303a:1001, 2026-12-01)",
                              'SUBSYSTEM=="tty", ENV{ID_VENDOR_ID}=="303a", ENV{ID_MODEL_ID}=="1001", '
                              'ENV{ID_SERIAL_SHORT}=="F4:12:FA:43:B1:08", SYMLINK+="selfright"'),
                "old-nano": ("# port-medium: old-nano = USB Serial (1a86:7523, 2026-10-02)",
                             'SUBSYSTEM=="tty", ENV{ID_VENDOR_ID}=="1a86", SYMLINK+="old-nano"')}

    def write_names(self, text):
        return True

    def kill(self, pid, sig):
        pass

    # watch: someone plugs a board in, then pulls another one out
    def watch_frames(self):
        base = self._ports[:2]
        extra = self._ports[2]
        return [base, base, base + [extra], base + [extra], [base[1], extra], [base[1], extra]]

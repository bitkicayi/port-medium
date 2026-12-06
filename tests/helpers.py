import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args, stdin=None, lang="en"):
    env = dict(os.environ, PYTHONPATH=ROOT, NO_COLOR="1", PM_LANG=lang)
    return subprocess.run([sys.executable, "-m", "port_medium", *args], input=stdin,
                          capture_output=True, text=True, cwd=ROOT, env=env, timeout=60)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def fake_root(tmp):
    """A tiny /sys + /dev: a cp2102 on ttyUSB0, an esp32-s3 on ttyACM0, a real pnp ttyS0, and placeholders."""
    pci = os.path.join(tmp, "sys/devices/pci0000:00/0000:00:14.0/usb1")
    # cp2102 on 1-1.2
    usb = os.path.join(pci, "1-1/1-1.2")
    for k, v in {"idVendor": "10c4", "idProduct": "ea60", "manufacturer": "Silicon Labs",
                 "product": "CP2102 USB to UART Bridge Controller", "serial": "0001"}.items():
        write(os.path.join(usb, k), v + "\n")
    intf = os.path.join(usb, "1-1.2:1.0")
    write(os.path.join(intf, "bInterfaceNumber"), "00\n")
    os.makedirs(os.path.join(intf, "ttyUSB0"))
    os.makedirs(os.path.join(tmp, "sys/bus/usb-serial/drivers/cp210x"))
    os.symlink(os.path.join(tmp, "sys/bus/usb-serial/drivers/cp210x"), os.path.join(intf, "ttyUSB0/driver"))
    # esp32-s3 native on 1-4, acm hangs off the interface itself
    usb2 = os.path.join(pci, "1-4")
    for k, v in {"idVendor": "303a", "idProduct": "1001", "product": "USB JTAG/serial debug unit",
                 "serial": "F4:12:FA:43:B1:08"}.items():
        write(os.path.join(usb2, k), v + "\n")
    intf2 = os.path.join(usb2, "1-4:1.0")
    write(os.path.join(intf2, "bInterfaceNumber"), "00\n")
    os.makedirs(os.path.join(tmp, "sys/bus/usb/drivers/cdc_acm"))
    os.symlink(os.path.join(tmp, "sys/bus/usb/drivers/cdc_acm"), os.path.join(intf2, "driver"))
    # placeholders: old kernels (serial8250 itself) and new ones (type 0)
    plat = os.path.join(tmp, "sys/devices/platform/serial8250")
    os.makedirs(os.path.join(plat, "serial8250:0/serial8250:0.1"))
    pnp = os.path.join(tmp, "sys/devices/pnp0/00:05")
    os.makedirs(pnp)
    cls = os.path.join(tmp, "sys/class/tty")
    os.makedirs(cls)
    for name, target, typ in (("ttyUSB0", os.path.join(intf, "ttyUSB0"), None), ("ttyACM0", intf2, None),
                              ("ttyS0", pnp, "4"), ("ttyS1", plat, "0"),
                              ("ttyS2", os.path.join(plat, "serial8250:0/serial8250:0.1"), "0"),
                              ("ttyS10", pnp, "4"), ("tty1", None, None)):
        d = os.path.join(cls, name)
        os.makedirs(d)
        if target:
            os.symlink(target, os.path.join(d, "device"))
        if typ:
            write(os.path.join(d, "type"), typ + "\n")
    dev = os.path.join(tmp, "dev")
    os.makedirs(os.path.join(dev, "serial/by-id"))
    for n in ("ttyUSB0", "ttyACM0", "ttyS0", "sda"):
        open(os.path.join(dev, n), "w").close()
    os.symlink("../../ttyUSB0", os.path.join(dev, "serial/by-id/usb-Silicon_Labs_CP2102-if00-port0"))
    os.symlink("ttyUSB0", os.path.join(dev, "esp-cam"))
    os.symlink("/proc/self/fd/0", os.path.join(dev, "stdin"))
    return tmp

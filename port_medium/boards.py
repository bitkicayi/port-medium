"""Who is probably on the other end of the cable.

vid:pid -> (chip, likely boards, native usb). "native" means the usb side *is* the
microcontroller, so the baud rate is a polite fiction and any value works.
These are guesses. A ch340 can be on anything; the table only says where it usually is.
"""
from __future__ import annotations

# (vid, pid): (chip, boards, native). pid None = any other product from that vendor.
TABLE: dict[tuple[str, str | None], tuple[str, str, bool]] = {
    ("10c4", "ea60"): ("cp2102", "esp32 devkit, nodemcu, esp32-cam-mb", False),
    ("10c4", "ea70"): ("cp2105", "dual uart bridge", False),
    ("10c4", "ea71"): ("cp2108", "quad uart bridge", False),
    ("10c4", None): ("silabs uart bridge", "usb-uart adapter", False),
    ("1a86", "7523"): ("ch340", "arduino nano/uno clone, esp32-cam-mb, wemos d1 mini", False),
    ("1a86", "7522"): ("ch340k", "arduino clone, esp8266 board", False),
    ("1a86", "5523"): ("ch341", "ch341 programmer", False),
    ("1a86", "55d4"): ("ch9102", "esp32 devkit (newer batches)", False),
    ("1a86", "55d3"): ("ch343", "esp32-s3 devkit (uart port)", False),
    ("1a86", None): ("wch uart bridge", "usb-uart adapter, arduino clone", False),
    ("0403", "6001"): ("ft232r", "ftdi cable, arduino pro mini adapter", False),
    ("0403", "6010"): ("ft2232", "jtag + uart combo (esp-prog?)", False),
    ("0403", "6011"): ("ft4232", "four uarts in a trench coat", False),
    ("0403", "6014"): ("ft232h", "ft232h breakout", False),
    ("0403", "6015"): ("ft231x", "ftdi basic adapter", False),
    ("0403", None): ("ftdi", "usb-uart adapter", False),
    ("067b", "2303"): ("pl2303", "usb-uart cable (possibly counterfeit)", False),
    ("067b", None): ("prolific", "usb-uart cable", False),
    ("2341", "0043"): ("atmega16u2", "arduino uno", False),
    ("2341", "0001"): ("atmega8u2", "arduino uno (an old one)", False),
    ("2341", "0042"): ("atmega16u2", "arduino mega 2560", False),
    ("2341", "0010"): ("atmega8u2", "arduino mega 2560 (an old one)", False),
    ("2341", "0058"): ("samd11", "arduino nano every", False),
    ("2341", "8036"): ("atmega32u4", "arduino leonardo", True),
    ("2341", "8037"): ("atmega32u4", "arduino micro", True),
    ("2341", "804d"): ("samd21", "arduino zero", True),
    ("2341", "8057"): ("samd21", "arduino nano 33 iot", True),
    ("2341", "805a"): ("nrf52840", "arduino nano 33 ble", True),
    ("2341", "0069"): ("ra4m1", "arduino uno r4 minima", True),
    ("2341", "1002"): ("esp32-s3 bridge", "arduino uno r4 wifi", False),
    ("2341", None): ("arduino", "some arduino", False),
    ("2a03", "0043"): ("atmega16u2", "arduino uno (arduino.org)", False),
    ("303a", "1001"): ("esp usb-serial/jtag", "esp32-s3, esp32-c3 or esp32-c6 (native usb)", True),
    ("303a", "0002"): ("esp32-s2 usb", "esp32-s2", True),
    ("303a", None): ("espressif native usb", "esp32-s2/s3 (tinyusb)", True),
    ("2e8a", "0005"): ("rp2040", "raspberry pi pico (micropython)", True),
    ("2e8a", "000a"): ("rp2040", "raspberry pi pico (pico-sdk usb stdio)", True),
    ("2e8a", None): ("rp2040/rp2350", "raspberry pi pico family", True),
    ("0483", "5740"): ("stm32 usb cdc", "stm32 board (native usb)", True),
    ("0483", "374b"): ("st-link v2-1", "stm32 nucleo / discovery", False),
    ("0483", "3752"): ("st-link v2-1", "stm32 nucleo / discovery", False),
    ("0483", "374e"): ("st-link v3", "stm32 nucleo (stlink-v3)", False),
    ("0483", "374f"): ("st-link v3", "stm32 nucleo (stlink-v3)", False),
    ("0483", "3753"): ("st-link v3", "stm32 nucleo (stlink-v3)", False),
    ("0483", None): ("stmicro", "something stm32", False),
    ("1209", "0d32"): ("odrive", "odrive v3", True),
    ("16c0", "0483"): ("teensy", "teensy (usb serial)", True),
    ("0d28", "0204"): ("daplink", "micro:bit or another daplink board", False),
    ("1366", None): ("segger j-link", "j-link virtual com port", False),
    ("1d50", "6018"): ("black magic probe", "black magic probe", True),
    ("239a", None): ("adafruit", "adafruit board (circuitpython?)", True),
    ("2886", None): ("seeed", "seeed studio board (xiao?)", True),
    ("04d8", "000a"): ("microchip cdc", "pic / microchip board", True),
}

# when the vendor is a stranger, the kernel driver still says what it is
DRIVERS: dict[str, tuple[str, str, bool]] = {
    "cp210x": ("silabs uart bridge", "usb-uart adapter", False),
    "ch341": ("wch uart bridge", "usb-uart adapter", False),
    "ftdi_sio": ("ftdi", "usb-uart adapter", False),
    "pl2303": ("prolific", "usb-uart cable", False),
    "cdc_acm": ("usb cdc acm", "something with native usb", True),
}

# serial numbers too common to tell two boards apart (cheap cp2102s all say 0001)
WEAK_SERIALS = {"0001", "0000", "00000000", "0123456789", "1234567890", "a50285bi", "a9008ztg"}


def guess(vid: str | None, pid: str | None, driver: str | None) -> tuple[str | None, str | None, bool]:
    vid = (vid or "").lower()
    pid = (pid or "").lower()
    hit = TABLE.get((vid, pid)) or TABLE.get((vid, None)) or DRIVERS.get(driver or "")
    if hit:
        return hit
    return None, None, False


def weak_serial(serial: str | None) -> bool:
    if not serial:
        return True
    s = serial.strip().lower()
    return s in WEAK_SERIALS or len(set(s)) == 1

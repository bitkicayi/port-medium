# changelog

the medium's session notes. names changed to protect the boards.

## unreleased

- `listen --follow` steps aside for flashers. it used to lock the port, so `pio run -t upload` got "busy" and the readme's "reconnects after every reflash" only came true if you closed the monitor first. now it drops the lock while following, watches `/proc` for esptool, `pio run -t upload`, `idf.py flash`, avrdude, `arduino-cli upload`, stm32flash and bossac, closes the port when one comes for it, and returns when it's gone. a plain `listen` still keeps the port to itself.
- `listen --follow --reset` reboots the board again every time it comes back. it used to finish booting in the moment before the port could be reopened, so the boot log, the one thing you reflash to see, was gone. noticed on a real esp32-s3, unplugged and replugged in the name of science. if the board is already talking when it's reopened (a flasher's own hard reset, caught live), it's left alone: one boot log is plenty.

## 0.1.0

- first séance.
- `list`: every usb serial port with its chip, usb id, serial number, usb socket, the boards it is usually found on, its other names, and who holds it. the 32 imaginary `ttyS` ports stay out of it.
- `listen`: a serial monitor with a guessed baud rate, timestamps, hex, a raw log, and `--follow` for boards that keep getting reflashed. any baud rate, including 74880, through termios2. the standard library and nothing else.
- `baud`: listens at every common rate and scores how much it sounds like words. `--reset` reboots esp32s and arduinos before each try, since most boards only talk while booting.
- `name`: permanent `/dev/<name>` links through one udev rule file. boards with no serial number, or the same `0001` as every other cheap cp2102, are tied to their usb socket, and it says so.
- `free`: names whoever holds a port, with a hint about how to close it, and asks them to quit.
- `watch`: says it when a board arrives or leaves.
- `doctor`: the dialout group, brltty eating ch340s, modemmanager, and what the kernel saw this boot.
- english and turkish, a man page in both, tab completion that knows your ports and names, and `--demo` for a desk full of boards you don't own.

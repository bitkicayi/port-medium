# changelog

the medium's session notes. names changed to protect the boards.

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

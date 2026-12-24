# changelog

the medium's session notes. names changed to protect the boards.

## unreleased

- `listen esp-cam nano` listens to several boards at once and starts every line with the name of whoever said it. each gets its own `--log` file.
- `listen --elf firmware.elf` translates esp32 and esp8266 crashes into functions and line numbers as they happen, and says so when the board is running a different build than the elf.
- `listen --grep REGEX` shows only the lines that match, with the match in red. `--log` still gets everything.
- `watch --json` writes one object per line, and `watch --exec COMMAND` runs something for every board that arrives, with the board described in `$PM_DEV` and friends.
- `pipx install git+https://github.com/bitkicayi/port-medium` works, man page included.
- `listen --follow` knows more flashers: `espflash flash` (and `cargo espflash`), `esphome run`, `west flash`, `picotool load` and teensy_loader_cli. the last two only talk to native usb boards, so a board behind a usb-uart chip keeps its listener. esphome updating over wifi is left to it.
- it looks at which program is running, not at which words are in its command line. `vim esptool.py` and `man avrdude` used to send the medium out of the room until you closed them. a firmware path with a folder called `dev` in it is no longer mistaken for a port either.
- `listen --follow --reset` really shows the boot log after a flash. a usb chip can keep what it heard at the flasher's speed and hand it over later, and that noise, or a board that was simply busy printing, passed for a boot log. now only a boot log does, and the noise isn't shown. noticed on a real esp32-s3 behind a ch343.
- `listen --reset` starts at the reboot, not with whatever the usb chip saved up since the last time somebody listened.
- several lines piped into `listen` at once all reach the board. only the first one did, for as long as the pipe stayed open.
- `listen --follow` on a built-in uart comes back to the same one. they all looked alike, so `ttyS4` could return as `ttyS0`.
- `listen --follow` on something that isn't a usb port, like a socat link, comes back when the link is made again. it used to wait forever. a bare `/dev/pts/3` isn't waited for: that number goes to somebody else's terminal next.
- exit code `4` means busy and nothing else. permission denied and other failures to open a port are `1`, as the readme always claimed.
- a `--log` file that can't be written, an impossible `--baud`, and a device that isn't a serial port get a sentence instead of a python traceback.

## 0.2.0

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

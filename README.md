# port-medium

yesterday my esp32 was `ttyUSB0`. today it's `ttyUSB1`, `ttyUSB0` is an arduino that only speaks at 9600, and a `screen` session i forgot about in another tab is holding it hostage.

so i hired a medium. it tells you who's on the other end of each cable, guesses what speed they speak at, gives them names that survive a reboot, and finds whoever is still holding the line. it runs in a terminal, needs nothing but python, and doesn't charge by the hour.

![a terminal session: four boards are listed with their chips and who holds them, the baud rate of an arduino clone is found by listening at every speed, a ball balancer's telemetry streams with timestamps, a permanent name is drafted, and the doctor blames brltty](docs/demo.gif)

made this for myself. use it if you want ([mit](LICENSE)). the spirits are guesses. the code is real.

## summon it (ubuntu 22.04 or newer)

```bash
git clone https://github.com/bitkicayi/port-medium.git
cd port-medium
make install
```

`make install` puts it in `~/.local/bin` with a man page (`man port-medium`) and tab completion that knows your ports and the names you gave them. `medium` works too, for when you're in a hurry. open a new terminal for the tab to wake up.
if your terminal still forgets the command, add `$HOME/.local/bin` to its `PATH`.
`make uninstall` sends it back. or skip installation and run `python3 -m port_medium` from the clone.

prefer pipx? `pipx install git+https://github.com/bitkicayi/port-medium`. that brings both commands, and the man page if your pipx is recent enough to link those, but no tab completion. pick one of the two, they'd put the same file in `~/.local/bin`.

it's python 3.10 or newer and the standard library. no pyserial, no pip, no virtualenv. you need to be in the `dialout` group to touch serial ports, which `port-medium doctor` checks for you.

## the séance

```bash
# who's there. chip, usb id, serial number, the boards it's usually on, and who's holding it
port-medium

# talk to the only board plugged in. the baud rate is guessed first
port-medium listen

# the usual evening: leave it running, flash from another terminal as often as you like.
# it steps aside when the flasher shows up and comes back when it leaves
port-medium listen esp-cam -b 115200 --time --follow --log run.log

# same, but every time it comes back it gets rebooted once more, so the boot log isn't missed
port-medium listen esp-cam -b 115200 --follow --reset

# what speed is it talking at? listens at every rate and scores how much it sounds like words
port-medium baud ttyUSB0

# a quiet board: reboot it first, most of them talk while booting
port-medium baud ttyUSB0 --reset

# 74880 works too, for esp8266 boot messages nobody else can read
port-medium listen ttyUSB0 -b 74880 --reset

# only the lines you care about. the log file still gets all of them
port-medium listen esp-cam --grep 'wifi|heap' --log run.log

# two boards talking to each other, side by side. every line says whose it is
port-medium listen esp-cam nano --time

# it crashed. which line was it on?
port-medium listen esp-cam --elf .pio/build/esp32cam/firmware.elf

# it doesn't speak text. fine
port-medium listen ttyUSB0 --hex

# /dev/esp-cam from now on, whichever ttyUSBn the kernel hands out
port-medium name ttyUSB0 esp-cam

# the names, and which ones are plugged in right now
port-medium name

# "device or resource busy": who, and please stop
port-medium free ttyUSB0

# say it when something arrives or leaves
port-medium watch

# and do something about it. the board is in $PM_DEV, $PM_NAME, $PM_USB_ID, $PM_SERIAL
port-medium watch --exec 'notify-send "$PM_DEV is here"'

# nothing shows up at all
port-medium doctor

# a made-up desk with four boards on it. nothing real is touched
port-medium --demo
```

## flashing while it listens

a serial port only has one pair of ears. if two programs read it at once, each one gets half the conversation, and the flasher's half is the one that matters. so a plain `listen` locks the port, and `esptool` or `pio run -t upload` gets "busy" until you close it.

with `--follow` it doesn't lock. instead it watches for flashers (esptool, `pio run -t upload`, `idf.py flash`, avrdude, `arduino-cli upload`, `espflash flash`, `esphome run`, `west flash`, `picotool load`, teensy_loader_cli, stm32flash, bossac) and politely leaves the room when one comes for its port, or for no port in particular, since those pick one by themselves. when the flasher is done it comes back, and with `--reset` it reboots the board so you see the new firmware's first words. flashers aimed at another port are ignored, and so are picotool and teensy_loader_cli when your board sits behind a usb-uart chip, since they can't reach it there. reading `esptool.py` in vim doesn't count as flashing.

it notices them a few times a second by reading `/proc`, which usually beats them to the port: they spend longer than that just waking up. a very fast one might catch it mid-sentence; flashers retry their first handshake anyway, so you'll at most see a line like "connecting…" one more time.
without `--follow` nothing changes: the port is locked, and the flasher is told so.

a port can be `ttyUSB0`, `USB0`, `/dev/ttyACM0`, a `/dev/serial/by-id/...` path or a name you gave it. with a single board plugged in you don't have to say which.
in `listen`, whatever you type goes to the board when you press enter (`--eol crlf` if it wants windows line endings). it also reads from a pipe: `echo "AT" | port-medium listen`. with several ports nothing is sent, since it couldn't know to whom, and `--log run.log` becomes `run.esp-cam.log` and `run.nano.log`. ctrl+c ends the séance.

`--json` on `list`, `baud` and `doctor` for scripts, and on `watch`, one object per line. exit codes: `0` fine, `1` failed, `2` usage, `3` no such port, `4` busy.

it speaks english, or turkish when your locale is turkish. `PM_LANG=en` or `PM_LANG=tr` overrules the locale.

## last words

an esp32 that crashes leaves a note: `Backtrace: 0x42010a34:0x3fcebc50 0x42045d24:0x3fcebc90`. with `--elf firmware.elf`, `listen` translates it as it arrives:

```
its last words, translated:
  0x42010a34  loop() at src/main.cpp:218
  0x42045d24  app_main at cores/esp32/main.cpp:56
```

it reads esp32, s2 and s3 backtraces, the two addresses a c3 or c6 leaves instead, and the esp8266's `epc1`. the reading is done by `addr2line` from the toolchain that built the firmware, which it finds in platformio's, esp-idf's and the arduino ide's folders, or in your `PATH`. the elf is read again for every crash, so `--follow` keeps up with reflashing. if the board says it's running a different build than the elf, you're told not to trust the lines.

## how it knows

**who's there.** `/sys/class/tty` knows each port's usb vendor and product id, and a small table turns those into a guess: `10c4:ea60` is a cp2102, which is usually an esp32 devkit; `303a:1001` is an esp32-s3 or c3 talking over its own usb. a ch340 can be on anything, so it says "probably". the 32 imaginary `ttyS` ports every pc has are left out.

**who's holding it.** `/proc/*/fd`. your own processes are named outright, with a hint about how to close them (`screen`: ctrl+a, then k). root's processes are private, but their names aren't, so modemmanager and brltty still get caught.

**the baud rate.** at the wrong speed text turns into `0x00`, `0xf0`, `0xfe`: mostly unprintable, and the printable bits are punctuation soup. at the right speed it's letters, digits and newlines. it listens 1.2 seconds at each rate, most likely first, and stops when one is clearly right. utf-8 and esp-idf's colored logs count as words. native usb boards (esp32-s3/c3 over usb, rp2040, leonardo, stm32 cdc) are skipped: the baud rate is a polite fiction there.

**names.** one udev rule per board, in `/etc/udev/rules.d/99-port-medium.rules`, matched on vendor, product and serial number. writing there needs root, so `name` shows you the rule, asks, and uses `sudo tee` for that one file. cheap cp2102 boards all have serial number `0001`, and ch340s have none, so for those the name goes to the usb socket instead, and it tells you so. the rule also tells modemmanager to leave the board alone. `name --forget esp-cam` removes one.

## when the spirits won't talk

**the board's led is on and nothing shows up.** the cable. some only carry power, and they look exactly like the real ones. try another one before anything else.

**a ch340 appears for a second, then vanishes.** ubuntu 22.04's brltty thinks it's a braille display and takes it. `sudo apt remove brltty`, unless you use one. `port-medium doctor` reads the kernel log and tells you if this happened.

**permission denied.** `sudo usermod -aG dialout $USER`, then log out and back in. if you're already in the group and it still says no, your session is older than your membership: `doctor` notices that too.

**device or resource busy, and it's my own `port-medium listen`.** it locks the port on purpose. run it with `--follow` and it makes room for flashers by itself.

**device or resource busy.** another monitor has it. `port-medium free ttyUSB0` names it and asks it to quit. the arduino ide's serial monitor, `pio device monitor` and a `screen` in a forgotten tab are the usual suspects.

**`baud` hears only noise at every speed.** the board's tx might be wired to the adapter's tx (it should be rx), or the board runs at something unusual. `--patience 3` for boards that only talk every few seconds.

**`baud` hears silence.** many boards only talk while booting: `--reset`. if that doesn't help either, it's waiting to be spoken to, or it isn't running at all.

**the esp32 reboots when i connect.** that's its auto-reset circuit reacting to the serial lines, and every monitor triggers it. it's a feature with poor timing.

**`listen --follow` came back, but the boot log is missing.** the board booted in the fraction of a second before the port could be opened again. add `--reset` and it gets rebooted once more on every return, this time with someone listening.

**the flasher waited, or `listen --follow` didn't step aside.** it only knows the flashers listed above. anything else, close the monitor yourself, or tell me which one it was.

**`listen --follow` didn't come back after reflashing.** esp32-s3/c3 boards change usb identity in download mode. once the flasher lets go and the board restarts, it comes back. if the board has no serial number and you plugged it into a different socket, it's a different socket.

**tab does nothing, or `man` says no manual entry.** open a new terminal. tab needs the `bash-completion` package; `man` finds the page through `~/.local/bin` being in your `PATH`.

this is still a medium, not an oscilloscope.

## poking the machine

```bash
make test   # fake /sys and /proc trees, real ptys, the demo desk
make lint   # pyflakes, bash -n on the completion, man --warnings on both man pages
make demo   # redraws docs/demo.gif (needs vhs)
```

the tests also refuse a message without a turkish translation. ci runs all of it on ubuntu 22.04 and 24.04, and the tests on python 3.14 too.
history lives in [CHANGELOG.md](CHANGELOG.md).

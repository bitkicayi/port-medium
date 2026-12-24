"""Every user-facing sentence, in english and turkish.

Language: --lang, else PM_LANG, else LC_ALL / LC_MESSAGES / LANG (tr* -> turkish), else english.
Command names and json keys are never translated.
"""
from __future__ import annotations

import os

LANGS = ("en", "tr")
_lang = "en"


def detect(env=None) -> str:
    env = os.environ if env is None else env
    for var in ("PM_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = env.get(var)
        if v:
            return "tr" if v.lower().startswith("tr") else "en"
    return "en"


def set_lang(lang=None) -> str:
    global _lang
    _lang = lang if lang in LANGS else detect()
    return _lang


def lang() -> str:
    return _lang


def _(key: str, **kw) -> str:
    en, tr = MSG[key]
    s = tr if _lang == "tr" else en
    return s.format(**kw) if kw else s


ARGPARSE_TR = {
    "usage: ": "kullanım: ",
    "positional arguments": "argümanlar",
    "options": "seçenekler",
    "show this help message and exit": "bu yardımı göster ve çık",
    "show program's version number and exit": "sürümü göster ve çık",
    "%(prog)s: error: %(message)s\n": "%(prog)s: hata: %(message)s\n",
    "invalid choice: %(value)r (choose from %(choices)s)": "geçersiz seçim: %(value)r (seçenekler: %(choices)s)",
    "invalid choice: %(value)r, maybe you meant %(closest)r? ": "geçersiz seçim: %(value)r, %(closest)r mı demek istedin? ",
    "the following arguments are required: %s": "şu argümanlar gerekli: %s",
    "unrecognized arguments: %s": "tanınmayan argümanlar: %s",
    "expected one argument": "bir değer bekleniyordu",
    "invalid %(type)s value: %(value)r": "geçersiz değer: %(value)r",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s: %(message)s",
}

MSG: dict[str, tuple[str, str]] = {
    # ---- general
    "app_desc": ("talks to whatever is on the other end of your usb serial cable.\n"
                 "finds it, names it, guesses its baud rate, and tells you who's been holding it.",
                 "usb seri kablonun öbür ucundakiyle konuşur.\n"
                 "onu bulur, adını koyar, baud hızını tahmin eder ve portu kimin tuttuğunu söyler."),
    "help_epilog": ("examples:\n"
                    "  port-medium                       who's there\n"
                    "  port-medium listen                talk to the only board, baud guessed\n"
                    "  port-medium listen esp-cam -b 115200 --time --follow\n"
                    "  port-medium baud ttyUSB0 --reset  reboot it and listen at every speed\n"
                    "  port-medium name ttyUSB0 esp-cam  /dev/esp-cam, forever\n"
                    "  port-medium free ttyUSB0          make the other monitor let go\n"
                    "  port-medium doctor                when nothing shows up at all\n\n"
                    "exit codes: 0 fine · 1 failed · 2 usage · 3 no such port · 4 port busy\n"
                    "more: man port-medium",
                    "örnekler:\n"
                    "  port-medium                       kim var\n"
                    "  port-medium listen                tek karta bağlan, baud tahminle\n"
                    "  port-medium listen esp-cam -b 115200 --time --follow\n"
                    "  port-medium baud ttyUSB0 --reset  kartı yeniden başlat, her hızda dinle\n"
                    "  port-medium name ttyUSB0 esp-cam  sonsuza dek /dev/esp-cam\n"
                    "  port-medium free ttyUSB0          portu tutan monitörü bıraktır\n"
                    "  port-medium doctor                hiçbir şey görünmüyorsa\n\n"
                    "çıkış kodları: 0 tamam · 1 başarısız · 2 kullanım · 3 port yok · 4 port meşgul\n"
                    "fazlası: man port-medium"),
    "cancelled": ("cancelled.", "iptal edildi."),
    "yes_answers": ("y,yes", "e,evet,y,yes"),
    "yn": ("[y/N]", "[e/H]"),
    "proceed": ("go ahead?", "devam edilsin mi?"),
    "need_yes": ("not a terminal, so nobody to ask. add --yes if you mean it.",
                 "terminal yok, soracak kimse yok. emin isen --yes ekle."),
    "demo_nothing": ("(demo) nothing was actually done.", "(demo) gerçekte hiçbir şey yapılmadı."),

    # ---- commands and options
    "c_list": ("who's there (the default)", "kim var (varsayılan)"),
    "c_listen": ("serial monitor: read the board, type to answer", "seri monitör: kartı oku, yazarak cevap ver"),
    "c_baud": ("guess the baud rate by listening at every speed", "her hızda dinleyerek baud hızını tahmin et"),
    "c_name": ("give a board a permanent /dev name (udev rule)", "karta kalıcı bir /dev adı ver (udev kuralı)"),
    "c_free": ("make whoever holds the port let go", "portu tutan kimse bıraktır"),
    "c_watch": ("say it whenever a board arrives or leaves", "bir kart takılınca ya da çıkınca söyle"),
    "c_doctor": ("why the board doesn't show up, or won't talk", "kart neden görünmüyor ya da konuşmuyor"),
    "h_lang": ("interface language", "arayüz dili"),
    "h_demo": ("a made-up desk with four boards on it (safe, touches nothing)",
               "üstünde dört kart olan uydurma bir masa (güvenli, hiçbir şeye dokunmaz)"),
    "h_json": ("machine-readable output", "makinenin okuyacağı çıktı"),
    "h_json_lines": ("one json object per line, as it happens", "olay oldukça satır başına bir json nesnesi"),
    "h_exec": ("shell command to run when a board arrives. the board is in $PM_DEV, $PM_NAME, $PM_USB_ID, $PM_SERIAL",
               "kart gelince çalışacak kabuk komutu. kart: $PM_DEV, $PM_NAME, $PM_USB_ID, $PM_SERIAL"),
    "h_port": ("ttyUSB0, USB0, /dev/ttyACM0 or a name you gave it. optional if only one board is here",
               "ttyUSB0, USB0, /dev/ttyACM0 ya da verdiğin ad. tek kart varsa gerekmez"),
    "h_ports": ("ttyUSB0, USB0, /dev/ttyACM0 or a name you gave it. several: all at once, each line labelled",
                "ttyUSB0, USB0, /dev/ttyACM0 ya da verdiğin ad. birden çoksa hepsi birden, her satır etiketli"),
    "h_baud": ("baud rate (default: guessed)", "baud hızı (varsayılan: tahmin edilir)"),
    "h_reset": ("reboot the board first (esp32 and arduino auto-reset)",
                "önce kartı yeniden başlat (esp32 ve arduino otomatik reset)"),
    "h_time": ("timestamp every line", "her satırın başına saat koy"),
    "h_hex": ("show bytes in hex, for boards that don't speak text", "baytları hex göster, metin konuşmayan kartlar için"),
    "h_grep": ("only show lines that match (--log still gets everything)",
               "sadece eşleşen satırları göster (--log yine her şeyi alır)"),
    "h_elf": ("firmware.elf of what's running: esp crash addresses become functions and line numbers",
              "çalışan yazılımın firmware.elf dosyası: esp çökme adresleri fonksiyon ve satır numarası olur"),
    "h_log": ("also append everything raw to FILE", "her şeyi ham haliyle FILE dosyasına da ekle"),
    "h_follow": ("when it's unplugged or reflashed, wait and reconnect. steps aside for flashers "
                 "(esptool, pio upload, idf.py flash, avrdude). with --reset: reboot it again on return",
                 "çıkarılınca ya da yeniden yüklenince bekle, tekrar bağlan. yükleyicilere yer açar "
                 "(esptool, pio upload, idf.py flash, avrdude). --reset ile: dönünce yeniden başlat"),
    "h_eol": ("what enter sends at the end of a line (default: lf)", "enter satır sonunda ne göndersin (varsayılan: lf)"),
    "h_noinput": ("listen only; ignore the keyboard", "sadece dinle, klavyeyi yok say"),
    "h_patience": ("seconds to listen at each speed (default 1.2)", "her hızda kaç saniye dinlensin (varsayılan 1.2)"),
    "h_name_args": ("port and new name, or just the name if one board is here. nothing: list names",
                    "port ve yeni ad, tek kart varsa sadece ad. hiçbiri: adları listele"),
    "h_forget": ("remove a name", "bir adı sil"),
    "h_dry": ("show the udev rule, write nothing", "udev kuralını göster, hiçbir şey yazma"),
    "h_yes": ("don't ask", "sorma"),

    # ---- list
    "no_spirits": ("nobody's here.", "kimse yok."),
    "no_spirits_hint": ("if the board's led is on and still nothing: the cable may be charge-only. "
                        "they look exactly like the real ones. `port-medium doctor` knows more.",
                        "kartın ışığı yanıyor ama yine de yoksa: kablo sadece şarj kablosu olabilir. "
                        "gerçeğinden ayırt edilemezler. `port-medium doctor` daha fazlasını bilir."),
    "one_spirit": ("one spirit is present.", "bir ruh var."),
    "n_spirits": ("{n} spirits are present.", "{n} ruh var."),
    "no_such_port": ("there's no {arg} here.", "burada {arg} yok."),
    "present_are": ("present: {names}", "mevcut: {names}"),
    "which_one": ("{n} spirits are here. say which one, e.g. port-medium listen ttyUSB0:",
                  "{n} ruh var. hangisi olduğunu söyle, örneğin port-medium listen ttyUSB0:"),
    "unknown_kind": ("something serial", "seri bir şey"),
    "builtin_uart": ("built-in uart", "dahili uart"),
    "serial_is": ("serial {s}", "seri no {s}"),
    "no_serial": ("no serial number", "seri numarası yok"),
    "probably": ("probably: {what}", "muhtemelen: {what}"),
    "native_usb": ("native usb, any baud works", "yerel usb, her baud olur"),
    "aka": ("also known as {names}", "diğer adı {names}"),
    "free": ("free", "boşta"),
    "no_access": ("you can't open it. `port-medium doctor` says why.", "açamıyorsun. nedenini `port-medium doctor` söyler."),
    "held_by": ("held by {comm} (pid {pid}).", "{comm} tutuyor (pid {pid})."),
    "maybe_held_by": ("probably held by {comm} (pid {pid}, not yours to see).",
                      "muhtemelen {comm} tutuyor (pid {pid}, içini göremiyorum)."),
    "hint_mm": ("modemmanager is checking whether it's a modem. it isn't. `port-medium name` adds a rule that tells it so.",
                "modemmanager bunun modem olup olmadığına bakıyor. değil. `port-medium name` ona bunu söyleyen bir kural ekler."),
    "hint_brltty": ("brltty thinks your board is a braille display. `sudo apt remove brltty`, unless you use one.",
                    "brltty kartını braille ekranı sanıyor. kullanmıyorsan `sudo apt remove brltty`."),
    "hint_screen": ("a screen session is still listening. inside it: ctrl+a, then k.",
                    "bir screen oturumu hâlâ dinliyor. içinde: ctrl+a, sonra k."),
    "hint_term": ("a terminal program is still listening.", "bir terminal programı hâlâ dinliyor."),
    "hint_pio": ("a platformio / idf.py monitor is still open. ctrl+c (idf.py: ctrl+]) closes it.",
                 "bir platformio / idf.py monitörü hâlâ açık. ctrl+c (idf.py: ctrl+]) kapatır."),
    "hint_esptool": ("esptool is flashing it. maybe let it finish.", "esptool karta yükleme yapıyor. bitirmesine izin ver belki."),
    "hint_mpy": ("a micropython tool (mpremote, thonny, rshell) has it.", "bir micropython aracı (mpremote, thonny, rshell) tutuyor."),
    "hint_odrive": ("odrivetool is talking to it.", "odrivetool onunla konuşuyor."),
    "hint_arduino": ("the arduino ide's serial monitor or plotter is open.", "arduino ide'nin seri monitörü ya da çizicisi açık."),
    "hint_vscode": ("a vs code serial monitor is open.", "bir vs code seri monitörü açık."),
    "hint_self": ("it's another port-medium. hello, me.", "başka bir port-medium. merhaba ben."),
    "hint_other": ("`port-medium free` can ask it to let go.", "`port-medium free` bırakmasını isteyebilir."),

    # ---- opening
    "busy": ("{port} is busy.", "{port} meşgul."),
    "busy_free": ("`port-medium free {port}` makes them let go.", "`port-medium free {port}` bıraktırır."),
    "no_access_long": ("no permission for {port}. you're probably not in the dialout group: `port-medium doctor`.",
                       "{port} için izin yok. büyük ihtimalle dialout grubunda değilsin: `port-medium doctor`."),
    "grep_hex": ("--grep looks for text, --hex shows bytes. pick one.",
                 "--grep metin arar, --hex bayt gösterir. birini seç."),
    "elf_hex": ("--elf reads crash messages, --hex shows bytes. pick one.",
                "--elf çökme mesajlarını okur, --hex bayt gösterir. birini seç."),
    "elf_many": ("--elf is one firmware, and these are several boards. listen to the one that crashes.",
                 "--elf tek bir yazılımdır, bunlarsa birden çok kart. çökeni tek başına dinle."),
    "elf_unreadable": ("can't read {path}: {err}", "{path} okunamıyor: {err}"),
    "elf_not_elf": ("{path} isn't an elf file. it's the firmware.elf next to firmware.bin, not the .bin itself.",
                    "{path} bir elf dosyası değil. gereken, firmware.bin'in yanındaki firmware.elf, .bin'in kendisi değil."),
    "elf_not_esp": ("this elf isn't for an esp32 or esp8266. those are the only last words i can read.",
                    "bu elf bir esp32 ya da esp8266 için değil. yalnızca onların son sözlerini okuyabiliyorum."),
    "elf_no_tool": ("no {name} here. it comes with the toolchain that built the firmware; put its bin folder in PATH.",
                    "{name} bulunamadı. yazılımı derleyen araç zinciriyle gelir; bin klasörünü PATH'e ekle."),
    "crash_title": ("its last words, translated:", "son sözlerinin çevirisi:"),
    "crash_unknown": ("none of those addresses are in {path}.", "bu adreslerin hiçbiri {path} içinde yok."),
    "crash_failed": ("couldn't translate the crash: {err}", "çökme çevrilemedi: {err}"),
    "crash_other_elf": ("careful: the board runs a different build than {path}. the lines above may be wrong.",
                        "dikkat: kartta {path} dosyasından farklı bir derleme var. yukarıdaki satırlar yanlış olabilir."),
    "log_failed": ("can't write the log to {path}: {err}", "log {path} dosyasına yazılamıyor: {err}"),
    "open_failed": ("couldn't open {port}: {err}", "{port} açılamadı: {err}"),

    # ---- baud
    "probing": ("listening to {port} at every speed…", "{port} her hızda dinleniyor…"),
    "with_reset": ("(rebooting it before each one)", "(her birinden önce yeniden başlatılıyor)"),
    "silence": ("(silence)", "(sessizlik)"),
    "verdict": ("→ {baud} baud. it speaks clearly.", "→ {baud} baud. net konuşuyor."),
    "verdict_next": ("port-medium listen {port} -b {baud}", "port-medium listen {port} -b {baud}"),
    "verdict_unsure": ("→ maybe {baud} baud, but it's mumbling. try --reset, or more --patience.",
                       "→ belki {baud} baud, ama mırıldanıyor. --reset ya da daha uzun --patience dene."),
    "all_silent": ("it said nothing at any speed.", "hiçbir hızda bir şey söylemedi."),
    "all_silent_hint": ("it might be shy: --reset reboots it, and most boards talk while booting. "
                        "or it only speaks when spoken to.",
                        "utangaç olabilir: --reset onu yeniden başlatır, çoğu kart açılırken konuşur. "
                        "ya da sadece kendisine bir şey sorulunca konuşuyordur."),
    "all_silent_hint_reset": ("not even while rebooting. its tx might not be wired to this adapter, or it's not running at all.",
                              "yeniden başlarken bile. tx ucu bu adaptöre bağlı olmayabilir ya da hiç çalışmıyordur."),
    "native_any_baud": ("{port} is native usb: the baud rate is a polite fiction, any value works.",
                        "{port} yerel usb: baud hızı kibar bir kurgu, her değer olur."),
    "left_mid_probe": ("{port} left in the middle of it.", "{port} tam ortasında gitti."),

    # ---- listen
    "finding_baud": ("finding {port}'s baud rate first (-b skips this)…", "önce {port} için baud hızı aranıyor (-b bunu atlar)…"),
    "baud_fallback": ("couldn't hear it clearly, so 115200. `port-medium baud --reset` tries harder.",
                      "net duyulmadı, 115200 kullanılıyor. `port-medium baud --reset` daha çok uğraşır."),
    "listening": ("🕯  {port} · {what} · {baud} baud.", "🕯  {port} · {what} · {baud} baud."),
    "listen_keys": ("type to answer, ctrl+c ends the séance.", "cevap vermek için yaz, ctrl+c seansı bitirir."),
    "left": ("{port} left. (unplugged, rebooted into something else, or the cable gave up)",
             "{port} gitti. (çıkarıldı, başka bir şey olarak yeniden başladı ya da kablo pes etti)"),
    "waiting_return": ("waiting for it to come back…", "geri dönmesi bekleniyor…"),
    "pty_gone": ("a pty doesn't come back: its number goes to the next terminal that opens. not waiting.",
                 "bir pty geri dönmez: numarası sıradaki terminale verilir. beklenmiyor."),
    "returned": ("it's back, as {port}.", "döndü, {port} olarak."),
    "reset_again": ("it booted before i got here. rebooting it once more for the boot log.",
                    "ben gelmeden açılmış. açılış logu için bir kez daha yeniden başlatılıyor."),
    "step_aside": ("🪄  {comm} (pid {pid}) wants {port}. stepping aside until it's done.",
                   "🪄  {comm} (pid {pid}) {port} portunu istiyor. işi bitene kadar kenara çekiliyorum."),
    "flasher_done": ("the flasher is done.", "yükleyici işini bitirdi."),
    "flashed_hint": ("(the new firmware probably booted already. --reset shows its boot log next time.)",
                     "(yeni yazılım büyük ihtimalle çoktan açıldı. açılış logu için bir dahaki sefere --reset.)"),
    "seance_over": ("séance over.", "seans bitti."),

    # ---- name
    "no_names": ("no names yet.", "henüz ad yok."),
    "no_names_hint": ("port-medium name ttyUSB0 esp-cam   → /dev/esp-cam, whatever ttyUSBn it gets",
                      "port-medium name ttyUSB0 esp-cam   → hangi ttyUSBn olursa olsun /dev/esp-cam"),
    "not_here_now": ("not here right now", "şu an takılı değil"),
    "names_file": ("kept in {path}", "{path} içinde tutuluyor"),
    "name_usage": ("name takes [PORT] NAME.", "name [PORT] AD alır."),
    "name_unknown": ("there's no name {alias}.", "{alias} diye bir ad yok."),
    "alias_format": ("'{alias}' won't do: letters, digits, . _ - only, and not starting with tty.",
                     "'{alias}' olmaz: sadece harf, rakam, . _ -, ve tty ile başlamasın."),
    "alias_taken": ("/dev/{alias} already exists and isn't ours. pick another name.",
                    "/dev/{alias} zaten var ve bizim değil. başka bir ad seç."),
    "name_not_usb": ("{port} is built in, its name never changes anyway.", "{port} dahili, adı zaten hiç değişmez."),
    "no_anchor": ("{port} has no serial number and udev doesn't know its usb path, so there's nothing to tie a name to.",
                  "{port} için seri numarası yok, udev de usb yolunu bilmiyor; adı bağlayacak bir şey yok."),
    "name_will": ("{port} will also be called /dev/{alias}, with this udev rule:",
                  "{port} bundan sonra /dev/{alias} olarak da anılacak, şu udev kuralıyla:"),
    "by_socket": ("! it has no serial number of its own (or one every board of its kind shares),\n"
                  "  so the name goes to the usb socket, not the board. same socket, same name.",
                  "! kendine ait bir seri numarası yok (ya da aynı türden her kartta aynı),\n"
                  "  bu yüzden ad karta değil usb soketine verilir. aynı soket, aynı ad."),
    "name_replaces": ("(replaces the old {alias})", "(eski {alias} yerine)"),
    "needs_sudo": ("writing to /etc needs sudo; it may ask for your password.",
                   "/etc'ye yazmak sudo ister; şifreni sorabilir."),
    "write_failed": ("couldn't write the rule.", "kural yazılamadı."),
    "named": ("✓ /dev/{alias} is here.", "✓ /dev/{alias} hazır."),
    "named_later": ("written. /dev/{alias} appears when the board is plugged in again.",
                    "yazıldı. /dev/{alias} kart yeniden takılınca görünür."),
    "forget_confirm": ("/dev/{alias} will be forgotten.", "/dev/{alias} unutulacak."),
    "forgotten": ("forgotten.", "unutuldu."),

    # ---- free
    "nobody_holds": ("nobody's holding {port}.", "{port}'u kimse tutmuyor."),
    "nobody_holds_hint": ("(nobody you can see. root's processes are private: sudo port-medium free)",
                          "(görebildiğin kimse. root'un süreçleri gizli: sudo port-medium free)"),
    "free_confirm": ("{n} process(es) will be asked to quit (SIGTERM): {pids}",
                     "{n} süreçten çıkması istenecek (SIGTERM): {pids}"),
    "kill_denied": ("not allowed to ask {comm} ({pid}).", "{comm} ({pid}) sürecine sormaya iznin yok."),
    "freed": ("✓ {port} is free.", "✓ {port} boşta."),
    "still_held": ("{port} is still held. it's not listening to polite requests.",
                   "{port} hâlâ tutuluyor. kibar ricaları dinlemiyor."),

    # ---- watch
    "watching": ("watching. plug something in. ctrl+c to stop.", "izleniyor. bir şey tak. durdurmak için ctrl+c."),
    "arrived": ("arrived:", "geldi:"),
    "exec_run": ("running: {cmd}", "çalıştırılıyor: {cmd}"),
    "exec_failed": ("`{cmd}` ended with {code}.", "`{cmd}` {code} ile bitti."),
    "departed": ("left:", "gitti:"),

    # ---- doctor
    "doctor_title": ("checking the room for interference.", "odada parazit var mı bakılıyor."),
    "doctor_ports": ("{n} port(s) here: {names}", "{n} port var: {names}"),
    "kernel_says": ("the kernel says (this boot, latest last):", "çekirdek diyor ki (bu açılış, en yenisi sonda):"),
    "dr_root": ("running as root: permissions are not the problem.", "root olarak çalışıyor: izinler sorun değil."),
    "dr_no_dialout_group": ("there's no dialout group here. this is not the ubuntu i know.",
                            "burada dialout grubu yok. bu benim bildiğim ubuntu değil."),
    "dr_dialout_ok": ("you're in the dialout group.", "dialout grubundasın."),
    "dr_dialout_relog": ("you're in dialout, but this session started before that.\n"
                         "log out and back in (or reboot). `newgrp dialout` works for one terminal.",
                         "dialout grubundasın ama bu oturum ondan önce açılmış.\n"
                         "çıkış yapıp tekrar gir (ya da yeniden başlat). tek terminal için `newgrp dialout`."),
    "dr_dialout_missing": ("you're not in the dialout group, so serial ports are off limits.\n"
                           "sudo usermod -aG dialout {user}   then log out and back in",
                           "dialout grubunda değilsin, seri portlar sana kapalı.\n"
                           "sudo usermod -aG dialout {user}   sonra çıkış yapıp tekrar gir"),
    "dr_brltty": ("brltty is installed. on ubuntu 22.04 it grabs ch340 boards as braille displays:\n"
                  "they appear for a second and vanish. `sudo apt remove brltty` if you don't need it.",
                  "brltty kurulu. ubuntu 22.04'te ch340 kartları braille ekranı sanıp kapıyor:\n"
                  "bir saniye görünüp kayboluyorlar. ihtiyacın yoksa `sudo apt remove brltty`."),
    "dr_mm": ("modemmanager is running. it pokes every new serial port for a few seconds to see if it's a modem.\n"
              "harmless mostly; boards named with `port-medium name` are left alone.",
              "modemmanager çalışıyor. her yeni seri portu birkaç saniye modem mi diye yokluyor.\n"
              "çoğunlukla zararsız; `port-medium name` ile adlandırılan kartlara dokunmaz."),
    "dr_k_enum": ("the kernel had trouble greeting a usb device this boot (descriptor read errors).\n"
                  "usual suspects: a flaky cable, an unpowered hub, a board drawing too much.",
                  "çekirdek bu açılışta bir usb cihazıyla tanışırken sorun yaşamış (descriptor hataları).\n"
                  "olağan şüpheliler: kötü kablo, güçsüz hub, fazla akım çeken kart."),
    "dr_k_power": ("a usb port reported over-current this boot. something drew more than it should.",
                   "bu açılışta bir usb portu aşırı akım bildirdi. bir şey olması gerekenden fazla çekmiş."),
    "dr_k_brltty": ("the kernel log shows brltty taking a board away this boot. that's the vanishing ch340.",
                    "çekirdek günlüğü bu açılışta brltty'nin bir kartı kaptığını gösteriyor. kaybolan ch340 bu."),
    "dr_no_ports": ("no serial ports at all. if the board's led is on, try another cable:\n"
                    "charge-only cables exist and they look exactly like the real ones.",
                    "hiç seri port yok. kartın ışığı yanıyorsa başka bir kablo dene:\n"
                    "sadece şarj eden kablolar var ve gerçeğinden ayırt edilemiyorlar."),
    "dr_no_access": ("{port} is here, but you can't open it.", "{port} burada ama açamıyorsun."),
    "dr_no_log": ("couldn't read the kernel log (journalctl -k). the adm group can.",
                  "çekirdek günlüğü okunamadı (journalctl -k). adm grubu okuyabilir."),
}

"""Lista podłączonych urządzeń i wiadomości o nowych. Korzysta z udev, więc niczego nie zgaduje po nazwach."""
import glob, os, re, subprocess, threading
from wspolne import t
RODZAJE = {"mysz": (t("Mouse", "Mysz"), "input-mouse-symbolic"), "klawiatura": (t("Keyboard", "Klawiatura"), "input-keyboard-symbolic"), "dysk": (t("USB drive", "Dysk USB"), "drive-harddisk-symbolic"), "dzwiek": (t("Audio device", "Urządzenie audio"), "audio-speakers-symbolic"),
           "kamera": (t("Camera", "Kamera"), "camera-video-symbolic"), "drukarka": (t("Printer board", "Płyta drukarki"), "printer-symbolic"), "siec": (t("Network adapter", "Karta sieciowa"), "network-wireless-symbolic"), "bluetooth": ("Bluetooth", "bluetooth-active-symbolic"),
           "dotyk": (t("Touchscreen", "Ekran dotykowy"), "input-tablet-symbolic"), "pad": (t("Game controller", "Kontroler do gier"), "input-gaming-symbolic"), "inne": (t("USB device", "Urządzenie USB"), "drive-removable-media-symbolic"), "ekran": (t("Graphics", "Karta graficzna"), "video-display-symbolic")}
PLYTY = {"1a86", "1d50", "2e8a", "0483", "10c4", "0403", "2341"}  # układy spotykane w drukarkach


def rodzaj(e):
    """e: właściwości z udev."""
    i = e.get("ID_USB_INTERFACES", "")
    if e.get("DEVTYPE") != "usb_device" or ":09" in i[:3] or e.get("TYPE", "").startswith("9/"): return None
    for wzor, r in ((":030102", "mysz"), (":08", "dysk"), (":0e", "kamera"), (":030101", "klawiatura"), (":01", "dzwiek"), (":e0", "bluetooth"), (":02", "drukarka")):
        if wzor in i: return "drukarka" if r == "drukarka" and e.get("ID_VENDOR_ID") in PLYTY else "siec" if r == "drukarka" else r
    return "drukarka" if e.get("ID_VENDOR_ID") in PLYTY else "inne"


def nazwa(e):
    n = e.get("ID_MODEL_FROM_DATABASE") or e.get("ID_MODEL", "").replace("_", " "); f = e.get("ID_VENDOR_FROM_DATABASE") or e.get("ID_VENDOR", "").replace("_", " ")
    if re.fullmatch(r"[0-9a-f]{4}", f or ""): f = ""
    if re.fullmatch(r"[0-9a-f]{4}", n or ""): n = ""
    f = re.sub(r",? (Inc|Ltd|Corp|Co|Technology|Semiconductor|Electronics)\b.*", "", f); return (f"{f} {n}" if f and f.lower() not in n.lower() else n).strip()[:60]


def _p(*a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired): return ""


def lista():
    """[(rodzaj, nazwa, szczegóły)] wszystkiego, co warto pokazać."""
    wynik = []
    for d in sorted(glob.glob("/sys/bus/usb/devices/[0-9]*-*")):
        if ":" in d: continue
        e = dict(x.split("=", 1) for x in _p("udevadm", "info", "-q", "property", "-p", d).splitlines() if "=" in x); r = rodzaj(e)
        if r: wynik.append((r, nazwa(e) or RODZAJE[r][0], f"USB {e.get('ID_VENDOR_ID', '?')}:{e.get('ID_MODEL_ID', '?')}"))
    for x in _p("lspci", "-mm").splitlines():
        c = re.findall(r'"([^"]*)"', x)
        if len(c) < 3: continue
        r = next((r for w, r in (("VGA", "ekran"), ("3D", "ekran"), ("Display", "ekran"), ("Audio", "dzwiek"), ("Network", "siec"), ("Ethernet", "siec")) if w in c[0]), None)
        if r: wynik.append((r, re.sub(r"\s*\[.*?\]", "", c[1]).replace("Advanced Micro Devices, Inc.", "AMD").replace(" Corporation", "") + " " + c[2], "PCI"))
    for f in glob.glob("/proc/bus/input/devices"):
        for b in open(f).read().split("\n\n"):
            n = re.search(r'Name="([^"]*)"', b)
            if n and "Bus=0003" not in b and re.search(r"touchpad|touchscreen|keyboard", n[1], re.I): wynik.append(("dotyk" if "screen" in n[1].lower() else "mysz" if "pad" in n[1].lower() else "klawiatura", n[1], t("Built-in", "Wbudowane")))
    return wynik


def pilnuj(co_zrobic):
    """Woła co_zrobic("add"|"remove"|"dysk", rodzaj, nazwa, ścieżka) z osobnego wątku."""
    def bieg():
        pr = subprocess.Popen(["udevadm", "monitor", "--udev", "--property", "--subsystem-match=usb", "--subsystem-match=block"], stdout=subprocess.PIPE, text=True); e, znane = {}, {}
        for x in pr.stdout:
            x = x.rstrip("\n")
            if x: k, _, v = x.partition("="); e[k] = v; continue
            a, d = e.get("ACTION"), e.get("DEVPATH")
            if e.get("SUBSYSTEM") == "usb" and e.get("DEVTYPE") == "usb_device" and a in ("add", "remove"):
                r = rodzaj(e) or znane.get(d, (None,))[0]; n = nazwa(e) or znane.get(d, ("", ""))[1]
                if r and a == "add": znane[d] = (r, n)
                if r: co_zrobic(a, r, n, "")
                if a == "remove": znane.pop(d, None)
            elif e.get("SUBSYSTEM") == "block" and a == "add" and e.get("ID_BUS") == "usb" and e.get("ID_FS_TYPE"): co_zrobic("dysk", "dysk", e.get("ID_FS_LABEL") or nazwa(e), e.get("DEVNAME", ""))
            e = {}
    threading.Thread(target=bieg, daemon=True).start()

"""Wspólne funkcje: lista drukarek w sieci, ustawienia ekranu i zapisywanie plików bez ryzyka uszkodzenia."""
import configparser, json, os, re, socket, tempfile

DOM = os.path.expanduser("~")
UST = os.environ.get("CRANBERRY_USTAWIENIA", DOM + "/.config/cranberry")
LISTA, STAN = UST + "/drukarki.json", os.environ.get("CRANBERRY_STAN", "/run/cranberry/drukarki.json")
EKRAN = os.environ.get("CRANBERRY_EKRAN", DOM + "/printer_data/config/KlipperScreen.conf")
CFG = os.environ.get("CRANBERRY_CFG", DOM + "/printer_data/config/printer.cfg")
PIERWSZY_PORT, PORT = 7126, 7125

try: JEZYK = open("/etc/drukarka/jezyk").read().strip()
except OSError: JEZYK = "pl"
def t(en, pl): return en if JEZYK == "en" else pl


# Cały wygląd zapisany jest w kolorach motywu Cranberry, a inne motywy tylko je podmieniają.
WZOR = ["#17131a", "#0f0c11", "#221a27", "#1c1620", "#2a2130", "#33283a", "#40334a", "#3d3046", "#2f2536", "#f3e9ee", "#a18fa8", "#d8315b", "#e6446c", "#ff8aa3", "#ff5c7a"]
MOTYWY = {
    "cranberry": ("Cranberry", "Cranberry", WZOR),
    "graphite": ("Graphite", "Grafit", ["#14171a", "#0d0f11", "#1e2226", "#191c20", "#262b30", "#2e343a", "#3a4148", "#363d44", "#2a2f35", "#eceff1", "#93a0aa", "#2f80d0", "#4090de", "#8cc2f5", "#5aa6ee"]),
    "forest": ("Forest", "Las", ["#131815", "#0c100e", "#1b231e", "#171d19", "#222c26", "#2a372f", "#35453b", "#31403a", "#26312a", "#e9f1ec", "#8fa598", "#2e8b57", "#3a9d66", "#8fd6ab", "#5fc489"]),
    "light": ("Light", "Jasny", ["#f4f2f5", "#ffffff", "#ffffff", "#e9e5eb", "#e8e4ea", "#e2dde5", "#d5cfd9", "#cdc6d1", "#dcd6df", "#221a27", "#6d6172", "#c22850", "#d8315b", "#b01f45", "#c22850"]),
}
def motyw():
    try: return next(m for m in [open(UST + "/motyw").read().strip()] if m in MOTYWY)
    except (OSError, StopIteration): return "cranberry"
def kolory(tekst):
    """Podmienia kolory w stylach na wybrany motyw. Przyjmuje i zwraca napis albo bajty."""
    if isinstance(tekst, bytes): return kolory(tekst.decode()).encode()
    nowe = dict(zip(WZOR, MOTYWY[motyw()][2])); return re.sub("|".join(WZOR), lambda m: nowe[m[0]], tekst)


def ramka():
    """Pasek z krzyżykiem nad małymi okienkami, w kolorach wybranego motywu."""
    for f in ("themerc", "close.xbm"):
        with open("/etc/xdg/openbox/ramka/" + f, encoding="utf-8") as x: zapisz(DOM + "/.themes/Cranberry/openbox-3/" + f, kolory(x.read()))


def wyglad_ekranu():
    """Język i jasny albo ciemny wygląd także na stronie Klippera."""
    try:
        with open(EKRAN, encoding="utf-8") as f: s = f.read()
    except OSError: return
    r, znak, auto = s.partition("#~#"); auto = re.sub(r"(?m)^#~# (theme|language) ?[=:].*\n", "", znak + auto)
    r = re.sub(r"(?m)^(theme|language) ?[=:].*\n", "", r); r = r.replace("[main]\n", f"[main]\nlanguage: {JEZYK}\n" + ("theme: material-light\n" if motyw() == "light" else ""), 1); zapisz(EKRAN, r + auto)


def zapisz(plik, tekst):
    """Zapis przez plik tymczasowy, więc zanik prądu nie zostawi połowy pliku."""
    kat = os.path.dirname(plik); os.makedirs(kat, exist_ok=True)
    fd, t = tempfile.mkstemp(dir=kat)
    with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(tekst); f.flush(); os.fsync(f.fileno())
    os.chmod(t, 0o644); os.replace(t, plik)


def wczytaj_json(plik, brak):
    try:
        with open(plik, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, type(brak)) else brak
    except (OSError, ValueError): return brak


def drukarki():
    """Lista z pominięciem wpisów, które ktoś zepsuł ręcznie."""
    dobre, porty = [], set()
    for d in wczytaj_json(LISTA, []):
        if isinstance(d, dict) and d.get("nazwa") and isinstance(d.get("ip"), str) and isinstance(d.get("lokalny"), int) and d["lokalny"] not in porty:
            porty.add(d["lokalny"]); dobre.append(d)
    return dobre


def zapisz_drukarki(lista): zapisz(LISTA, json.dumps(lista, ensure_ascii=False, indent=1))


def czysta_nazwa(n): return re.sub(r"[^\w .-]", "", str(n), flags=re.U).strip()[:24] or t("Network printer", "Drukarka w sieci")


def dodaj(nazwa, ip, mac="", port=PORT):
    lista = drukarki(); nazwa = czysta_nazwa(nazwa)
    for d in lista:
        if (mac and d.get("mac") == mac) or (d["ip"] == ip and d.get("port", PORT) == port): d.update(ip=ip, mac=mac or d.get("mac", ""), port=port); zapisz_drukarki(lista); return d
    zajete = {d["nazwa"].lower() for d in lista} | {"drukarka", "printer"}; baza, n = nazwa, 2
    while nazwa.lower() in zajete: nazwa = f"{baza} {n}"; n += 1
    lokalny = PIERWSZY_PORT
    while lokalny in {d["lokalny"] for d in lista}: lokalny += 1
    d = dict(nazwa=nazwa, ip=ip, mac=mac, port=port, lokalny=lokalny); zapisz_drukarki(lista + [d]); return d


def usun(nazwa): zapisz_drukarki([d for d in drukarki() if d["nazwa"] != nazwa])


def bez_drukarki():
    """Czy lokalny Klipper działa tylko na niby."""
    try:
        with open(CFG, encoding="utf-8") as f: return bool(re.search(r"^\s*serial:.*(klipper_host_mcu|PODLACZ)", f.read(), re.M))
    except OSError: return True


def ustaw_ekran():
    """Wpisuje drukarki do KlipperScreena. Zwraca prawdę, gdy coś się zmieniło. Reszty ustawień nie rusza."""
    try:
        with open(EKRAN, encoding="utf-8") as f: stary = f.read()
    except OSError: stary = ""
    reczna, znak, auto = stary.partition("#~#"); sekcje = re.split(r"(?m)^(?=\[)", reczna)
    inne = [s.rstrip() for s in sekcje if s.strip() and not s.startswith("[printer ")]
    if not any(s.startswith("[main]") for s in inne): inne.insert(0, f"[main]\nlanguage: {JEZYK}\nshow_cursor: True\nuse_dpms: False")
    lista = drukarki(); nowe = [(d["nazwa"], d["lokalny"]) for d in lista]
    if not lista or not bez_drukarki(): nowe.append((t("Printer", "Drukarka"), PORT))
    tekst = "\n\n".join(inne + [f"[printer {n}]\nmoonraker_host: 127.0.0.1\nmoonraker_port: {p}" for n, p in nowe]) + "\n\n" + znak + auto
    c = configparser.ConfigParser(interpolation=None, strict=True); c.read_string(tekst.partition("#~#")[0])  # nie zapisuj czegoś, czego ekran nie przeczyta
    if tekst == stary: return False
    zapisz(EKRAN, tekst); return True


def przejmij_reczne():
    """Drukarki dopisane ręcznie z adresem IP przenosi na listę, żeby ich adres był pilnowany."""
    try:
        with open(EKRAN, encoding="utf-8") as f: t = f.read().partition("#~#")[0]
        c = configparser.ConfigParser(interpolation=None, strict=False); c.read_string(t)
    except (OSError, configparser.Error): return
    for s in c.sections():
        if not s.startswith("printer "): continue
        h = c[s].get("moonraker_host", "")
        try: socket.inet_aton(h)
        except OSError: continue
        if h.count(".") == 3 and not h.startswith("127."): dodaj(s[8:], h, port=c[s].getint("moonraker_port", PORT))

#!/usr/bin/python3
"""Ustawienia Cranberry OS."""
import glob, json, os, re, socket, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wyglad import *  # noqa
import urzadzenia
DOM, SZABLONY, KAT = w.DOM, w.DOM + "/klipper/config", os.path.dirname(os.path.abspath(__file__))
def root(*a, **k): return p("sudo", "-n", *a, **k)
def dziala(u): return p("systemctl", "is-active", "-q", u)[0] == 0
def gb(b): return f"{b / 1e6:.0f} MB" if b < 1e9 else f"{b / 1e9:.0f} GB" if b > 9e9 else f"{b / 1e9:.1f} GB"


class Ustawienia(Okno):
    def __init__(self):
        self.znalezione = None
        super().__init__(t("Settings", "Ustawienia"), [("drukarki", t("Printers", "Drukarki"), "printer-symbolic", self.drukarki), ("siec", t("Network", "Sieć"), "network-wireless-symbolic", self.siec), ("ekran", t("Display and sound", "Ekran i dźwięk"), "video-display-symbolic", self.ekran),
            ("wyglad", t("Theme and language", "Motyw i język"), "applications-graphics-symbolic", self.wyglad), ("urzadzenia", t("Devices", "Urządzenia"), "drive-removable-media-symbolic", self.urzadzenia), ("dodatki", t("Add-ons", "Dodatki"), "list-add-symbolic", self.dodatki), ("ssh", t("Remote access", "Dostęp zdalny"), "system-lock-screen-symbolic", self.ssh), ("system", "System", "computer-symbolic", self.system)])

    def znacznik(self, plik, tak):
        if tak: open(DOM + plik, "w").close()
        elif os.path.exists(DOM + plik): os.remove(DOM + plik)
    def nowy_ekran(self): p("pkill", "-f", "KlipperScreen-env/bin/python")  # pasek od razu uruchomi go z nowymi ustawieniami

    # --- drukarki
    def odswiez_ekran(self):
        if w.ustaw_ekran(): self.nowy_ekran()

    def drukarki(self):
        lista = w.drukarki(); host = socket.gethostname(); opisy = {}
        for d in lista:
            def usun(_b, d=d):
                if self.pytanie(t(f"Remove {d['nazwa']}?", f"Usunąć drukarkę {d['nazwa']}?"), t("Remove", "Usuń")): w.usun(d["nazwa"]); self.odswiez_ekran(); self.otworz("drukarki")
            k = self.karta(d["nazwa"], " ", prawa=[guzik(t("Remove", "Usuń"), usun)], ikona="printer-symbolic"); opisy[d["nazwa"]] = k.opis
        if not w.bez_drukarki(): self.karta(t("USB printer", "Drukarka USB"), t("Connected directly to this computer", "Podłączona bezpośrednio do tego komputera"), prawa=[guzik(t("Disconnect", "Odłącz"), lambda b: self.wykonaj(b, "drukarka", "odlacz"))], ikona="printer-symbolic")
        def stany():
            for s in w.wczytaj_json(w.STAN, []):
                o = opisy.get(s["nazwa"])
                if not o: continue
                x = {"dziala": t("Connected", "Połączona"), "sprawdzam": t("Connecting...", "Łączenie...")}.get(s["stan"], "")
                o.set_text(" · ".join(x for x in (x, s["opis"], s["ip"], f"{t('address for OrcaSlicer', 'adres dla OrcaSlicera')}: {host}.local:{s['lokalny']}") if x))
                for kl in ("dobrze", "uwaga", "cien"): o.get_style_context().remove_class(kl)
                o.get_style_context().add_class("dobrze" if s["stan"] == "dziala" else "uwaga"); o.show()
        stany(); self.co_chwile(stany); kr = Gtk.Spinner()
        self.karta(t("Add network printer", "Dodaj drukarkę sieciową"), t("Finds printers with Klipper and Moonraker on your network", "Wyszukuje w sieci drukarki z Klipperem i Moonrakerem"), prawa=[kr, guzik(t("Enter address", "Wpisz adres"), self.po_adresie), guzik(t("Search", "Szukaj"), lambda b: self.szukaj(b, kr), not lista)])
        if self.znalezione is not None:
            nowe = [z for z in self.znalezione if not any(z["mac"] and z["mac"] == d.get("mac") or z["ip"] == d["ip"] for d in lista)]
            if not nowe: self.karta(t("No new printers found", "Nie znaleziono nowych drukarek"), t("Check that the printer is on and connected to the same network", "Sprawdź, czy drukarka jest włączona i połączona z tą samą siecią"), "uwaga")
            for z in nowe: self.karta(w.czysta_nazwa(z["nazwa"]), z["ip"], prawa=[guzik(t("Add", "Dodaj"), lambda _b, z=z: self.dodaj(z["nazwa"], z["ip"], z["mac"]), True)], ikona="printer-symbolic")
        k2 = self.karta(t("Printer on USB cable", "Drukarka na kablu USB"), czytaj(os.path.dirname(w.CFG) + "/plyta.txt").partition("\n")[2] or t("Board with Klipper firmware connected to this computer", "Płyta z oprogramowaniem Klipper podłączona do tego komputera"), prawa=[guzik(t("Models", "Modele"), lambda _b: self.modele()), guzik(t("Detect", "Wykryj"), lambda b: self.wykonaj(b, "sprawdz-plyte", karta=k2, lim=200))])

    def szukaj(self, b, kr):
        b.set_sensitive(False); kr.start()
        def koniec(r): self.znalezione = r if isinstance(r, list) else []; self.otworz("drukarki"); self.znalezione = None
        self.w_tle(lambda: json.loads(p(sys.executable, KAT + "/siec.py", "szukaj", lim=90)[1]), koniec)

    def dodaj(self, nazwa, ip, mac=""):
        n = self.wpisz(t("Printer name", "Nazwa drukarki"), "", tekst=w.czysta_nazwa(nazwa))
        if n: w.dodaj(n, ip, mac); self.odswiez_ekran(); self.otworz("drukarki")

    def po_adresie(self, _b):
        a = self.wpisz(t("Printer address", "Adres drukarki"), "192.168.0.50")
        if a is None: return
        a = re.sub(r"^https?://", "", a.strip()).strip("/").split(":")[0]
        if not re.fullmatch(r"[A-Za-z0-9.-]{3,80}", a): self.info(t("Invalid address", "Nieprawidłowy adres")); return
        def sprawdz(): ip = socket.gethostbyname(a); h = json.load(urllib.request.urlopen(f"http://{ip}:7125/printer/info", timeout=6)); return ip, h.get("result", {}).get("hostname") or t("Printer", "Drukarka")
        self.w_tle(sprawdz, lambda r: self.dodaj(r[1], r[0]) if isinstance(r, tuple) else self.info(t("Moonraker is not responding at this address", "Moonraker nie odpowiada pod tym adresem")))

    def wykonaj(self, b, *pol, karta=None, lim=60):
        b.set_sensitive(False)
        def koniec(r):
            b.set_sensitive(True); self.odswiez_ekran()
            if karta: karta.opis.set_text(r[1] if isinstance(r, tuple) else str(r)); karta.opis.show()
            else: self.otworz(self.strona)
        if karta: karta.opis.set_text(t("Detecting... This can take a minute", "Wykrywanie... Może potrwać minutę")); karta.opis.show()
        self.w_tle(lambda: p(*pol, lim=lim), koniec)

    def modele(self):
        if w.bez_drukarki(): self.info(t("Connect and detect the printer board first", "Najpierw podłącz i wykryj płytę drukarki")); return
        self.czysto(t("Printer models", "Modele drukarek")); pole = Gtk.Entry(placeholder_text=t("Search model", "Szukaj modelu")); self.tresc.pack_start(pole, False, False, 0); l = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.tresc.pack_start(l, False, False, 0)
        pliki = {os.path.basename(f)[8:-4].replace("-", " "): f for f in sorted(glob.glob(SZABLONY + "/printer-*.cfg"))}
        def rysuj(*_):
            for x in l.get_children(): x.destroy()
            for n in [n for n in pliki if all(s in n for s in pole.get_text().lower().split())][:25]: l.pack_start(guzik(n, lambda _b, n=n: self.wpisz_model(n, pliki[n])), False, False, 0)
            l.show_all()
        pole.connect("changed", rysuj); rysuj(); self.tresc.show_all()

    def wpisz_model(self, nazwa, plik):
        if not self.pytanie(t(f"Use the configuration for {nazwa}?\n\nIt must match your exact printer and board. A wrong configuration can damage the printer or cause incorrect heating. The current one will be backed up.", f"Użyć konfiguracji {nazwa}?\n\nMusi dokładnie pasować do Twojej drukarki i płyty. Niewłaściwa może uszkodzić drukarkę albo źle sterować grzaniem. Obecna zostanie w kopii."), t("Use", "Użyj")): return
        stare = czytaj(w.CFG); m = re.search(r"(?ms)^\[mcu\]\n.*?(?=^\[|\Z)", stare); nowe = re.sub(r"(?ms)^\[mcu\]\n.*?(?=^\[|\Z)", lambda _m: m[0].rstrip() + "\n\n", czytaj(plik) + "\n", count=1)
        if not re.search(r"^\[virtual_sdcard\]", nowe, re.M): nowe = "[include mainsail.cfg]\n" + nowe
        w.zapisz(w.CFG + ".kopia", stare + "\n"); w.zapisz(w.CFG, nowe)
        def restart():
            p("systemctl", "restart", "klipper"); stan = {}
            for _ in range(20):
                time.sleep(2)
                try: stan = json.load(urllib.request.urlopen("http://127.0.0.1:7125/printer/info", timeout=4))["result"]
                except Exception: continue
                if stan.get("state") in ("ready", "error", "shutdown"): break
            if stan.get("state") != "ready": w.zapisz(w.CFG, stare + "\n"); p("systemctl", "restart", "klipper"); return t("This configuration does not match. The previous one was restored.\n", "Ta konfiguracja nie pasuje. Przywrócono poprzednią.\n") + str(stan.get("state_message", ""))[:300]
            return t("Configuration applied. Check every axis, endstop and temperature before printing.", "Zastosowano konfigurację. Przed drukiem sprawdź każdą oś, krańcówki i temperatury.")
        self.w_tle(restart, lambda r: (self.otworz("drukarki"), self.info(str(r))))

    # --- sieć
    def siec(self):
        k = self.karta(t("Connection", "Połączenie"), "...", ikona="network-wireless-symbolic")
        def stan():
            a = re.findall(r"inet (\d+\.\d+\.\d+\.\d+)", p("ip", "-4", "-o", "addr", "show", "scope", "global")[1]); s = [x.split(":", 1)[1] for x in p("nmcli", "-t", "-e", "no", "-f", "ACTIVE,SSID", "device", "wifi")[1].splitlines() if x.startswith(("yes:", "tak:"))]; return a, s
        self.w_tle(stan, lambda r: k.opis.set_text(f"{r[1][0] if r[1] else t('Cable', 'Kabel')} · {', '.join(r[0])}" if isinstance(r, tuple) and r[0] else t("Not connected", "Brak połączenia")))
        def szukaj(b): b.set_sensitive(False); self.w_tle(lambda: (p("nmcli", "radio", "wifi", "on"), p("nmcli", "device", "wifi", "rescan"), time.sleep(3), p("nmcli", "-t", "-e", "no", "-f", "SIGNAL,SECURITY,SSID", "device", "wifi", "list"))[3][1], pokaz)
        def pokaz(r):
            self.otworz("siec"); widziane = set()
            for x in (r if isinstance(r, str) else "").splitlines():
                c = x.split(":", 2)
                if len(c) < 3 or not c[2] or c[2] in widziane or len(widziane) > 14 or not c[0].isdigit(): continue
                widziane.add(c[2]); kk = self.karta(c[2], f"{t('Signal', 'Sygnał')} {c[0]}%", ikona="network-wireless-symbolic"); b = guzik(t("Connect", "Połącz"), lambda b, s=c[2], h=c[1] not in ("", "--"), kk=kk: polacz(b, s, h, kk)); b.set_valign(Gtk.Align.CENTER); kk.pack_end(b, False, False, 0)
            if not widziane: self.karta(t("No Wi-Fi networks found", "Nie znaleziono sieci Wi-Fi"), t("Check that a Wi-Fi adapter is installed and enabled", "Sprawdź, czy karta Wi-Fi jest podłączona i włączona"), "uwaga")
            self.tresc.show_all()
        def polacz(b, s, zabezp, kk):
            h = self.wpisz(s, t("Password", "Hasło"), True) if zabezp else ""
            if h is None: return
            b.set_sensitive(False); kk.opis.set_text(t("Connecting...", "Łączenie...")); a = ["nmcli", "--wait", "40", "device", "wifi", "connect", s] + (["password", h] if h else [])
            self.w_tle(lambda: p(*a, lim=50), lambda r: self.otworz("siec") if isinstance(r, tuple) and r[0] == 0 else (b.set_sensitive(True), kk.opis.set_text(t("Connection failed. Check the password", "Nie udało się połączyć. Sprawdź hasło"))))
        self.karta("Wi-Fi", t("Available networks", "Dostępne sieci"), prawa=[guzik(t("Search", "Szukaj"), szukaj)])
        host = socket.gethostname()
        def nazwa(_b):
            n = self.wpisz(t("Device name", "Nazwa urządzenia"), "cranberry", tekst=host)
            if n is None or n == host: return
            if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?", n): self.info(t("Use lowercase letters, digits and hyphens", "Użyj małych liter bez polskich znaków, cyfr i myślnika")); return
            root("hostnamectl", "set-hostname", n); root("sed", "-i", f"s/^127.0.1.1.*/127.0.1.1 {n}/", "/etc/hosts"); root("systemctl", "restart", "avahi-daemon"); self.otworz("siec")
        self.karta(t("Device name", "Nazwa urządzenia"), f"http://{host}.local", prawa=[guzik(t("Change", "Zmień"), nazwa)])

    # --- ekran i dźwięk
    def suwak(self, tytul, wartosc, ustaw, brak, ikona, od=0):
        if wartosc is None: self.karta(tytul, brak, ikona=ikona); return
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, od, 100, 5); s.set_draw_value(False); s.set_value(wartosc); s.czeka = 0
        def zmiana(s):
            if s.czeka: GLib.source_remove(s.czeka)
            def teraz(): s.czeka = 0; ustaw(int(s.get_value())); return False
            s.czeka = GLib.timeout_add(120, teraz)
        s.connect("value-changed", zmiana); self.karta(tytul, prawa=[s], ikona=ikona)

    def ekran(self):
        k = sorted(glob.glob("/sys/class/backlight/*")); maks = int(czytaj(k[0] + "/max_brightness", "0") or 0) if k else 0
        def jasnosc(v):
            try: open(k[0] + "/brightness", "w").write(str(max(1, maks * v // 100)))
            except OSError: pass
        self.suwak(t("Brightness", "Jasność"), int(czytaj(k[0] + "/brightness", "0")) * 100 // maks if maks else None, jasnosc, t("Not supported by this display", "Ten ekran nie obsługuje regulacji"), "display-brightness-symbolic", 5)
        g = re.search(r"\[(\d+)%\]", p("amixer", "-M", "sget", "Master")[1]); self.suwak(t("Volume", "Głośność"), int(g[1]) if g else None, lambda v: p("amixer", "-q", "-M", "sset", "Master", f"{v}%", "unmute"), t("Sound card not detected", "Nie wykryto karty dźwiękowej"), "audio-volume-high-symbolic")
        karty = re.findall(r"(?m)^\s*(\d+) \[\w+\s*\]: (.+)$", czytaj("/proc/asound/cards")); wybrana = re.search(r"pcm.card (\d+)", czytaj("/etc/asound.conf"))
        if karty:
            lista = Gtk.ComboBoxText(); [lista.append(i, n.split(" - ")[-1][:30]) for i, n in karty]; lista.set_active_id(wybrana[1] if wybrana else karty[0][0]); ko = None
            def gra(_b): self.w_tle(lambda: root("/usr/local/sbin/dzwiek", "test"), lambda r: (ko.opis.set_text(r[1]), ko.opis.show()))
            lista.connect("changed", lambda c: root("/usr/local/sbin/dzwiek", "numer", c.get_active_id())); ko = self.karta(t("Output device", "Urządzenie wyjściowe"), prawa=[lista, guzik(t("Test", "Testuj"), gra)], ikona="audio-speakers-symbolic")
        def cicho(tak): p("systemctl", "start" if tak else "stop", "tryb-cichy"); self.znacznik("/.dodatek-tryb-cichy", tak)
        self.karta(t("Quiet mode", "Tryb cichy"), t("Less heat and fan noise, lower performance", "Mniej ciepła i hałasu, niższa wydajność"), prawa=[self.przelacznik(dziala("tryb-cichy"), cicho)], ikona="weather-clear-night-symbolic")

    # --- motyw i język
    def wyglad(self):
        r = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=2, selection_mode=Gtk.SelectionMode.NONE, row_spacing=12, column_spacing=12, homogeneous=True); self.tresc.pack_start(r, False, False, 0); obecny = w.motyw()
        for i, (en, pl, k) in w.MOTYWY.items():
            b = Gtk.Button(); s = Gtk.CssProvider(); s.load_from_data(f"button{{background:{k[0]};border:3px solid {k[11] if i == obecny else k[6]};border-radius:16px;padding:16px;box-shadow:none}} label{{color:{k[9]};font-weight:600}} .a{{background:{k[11]};border-radius:6px;min-height:12px}} .c{{background:{k[5]};border-radius:6px;min-height:12px}}".encode())
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); e = Gtk.Label(label=t(en, pl), xalign=0); a, c = Gtk.Box(), Gtk.Box(); a.get_style_context().add_class("a"); c.get_style_context().add_class("c"); [v.pack_start(x, False, False, 0) for x in (e, a, c)]; b.add(v)
            for x in (b, e, a, c): x.get_style_context().add_provider(s, 900)
            b.connect("clicked", lambda _b, i=i: self.zastosuj(motyw=i)); r.add(b)
        for x in r.get_children(): x.set_can_focus(False)
        self.karta("English" if w.JEZYK == "en" else "Polski", t("System language", "Język systemu"), prawa=[guzik("Polski" if w.JEZYK == "en" else "English", lambda _b: self.zastosuj(jezyk="pl" if w.JEZYK == "en" else "en"))], ikona="preferences-desktop-locale-symbolic")

    def zastosuj(self, motyw=None, jezyk=None):
        if motyw: w.zapisz(w.UST + "/motyw", motyw)
        if jezyk: root("/usr/local/sbin/ustaw-jezyk", jezyk)
        # świeży proces, bo język i motyw czyta się przy starcie; potem od nowa rusza cały ekran, bez przerywania wydruku
        subprocess.run([sys.executable, "-c", "import wspolne; wspolne.wyglad_ekranu()"], cwd=KAT); p("systemctl", "restart", "--no-block", "ekran")

    # --- urządzenia i dyski
    def urzadzenia(self):
        def dyski(r):
            d = os.statvfs("/"); self.karta(t("Internal storage", "Dysk wewnętrzny"), t(f"{gb(d.f_bavail * d.f_frsize)} free of {gb(d.f_blocks * d.f_frsize)}", f"{gb(d.f_bavail * d.f_frsize)} wolne z {gb(d.f_blocks * d.f_frsize)}"), ikona="drive-harddisk-symbolic")
            try: usb = json.loads(r[1])
            except (ValueError, TypeError): usb = []
            for x in usb:
                def rob(_b, *a): k = root("/usr/local/sbin/dysk-usb", *a); self.info(k[1]); self.otworz("urzadzenia")
                if x["gdzie"]: self.karta(x["nazwa"], t(f"{gb(x['wolne'])} free of {gb(x['rozmiar'])} · used for print files", f"{gb(x['wolne'])} wolne z {gb(x['rozmiar'])} · używany na pliki do druku"), "dobrze", prawa=[guzik(t("Eject", "Wysuń"), lambda b, x=x: rob(b, "odlacz", x["dysk"]))], ikona="media-removable-symbolic")
                else: self.karta(x["nazwa"], f"{gb(x['rozmiar'])} · {x['system']}", prawa=[guzik(t("Use once", "Użyj raz"), lambda b, x=x: rob(b, "podlacz", x["dysk"])), guzik(t("Always use", "Używaj zawsze"), lambda b, x=x: rob(b, "podlacz", x["dysk"], "zawsze"), True)], ikona="media-removable-symbolic")
            for rodz, n, szcz in urzadzenia.lista():
                if rodz != "dysk": self.karta(n, f"{urzadzenia.RODZAJE[rodz][0]} · {szcz}", ikona=urzadzenia.RODZAJE[rodz][1])
            self.tresc.show_all()
        self.w_tle(lambda: root("/usr/local/sbin/dysk-usb", "lista"), dyski)

    # --- dodatki
    def dodatki(self):
        self.karta("Internet", t("Web browser", "Przeglądarka"), prawa=[self.przelacznik(os.path.exists(DOM + "/.przegladarka-wlaczona"), lambda tak: self.znacznik("/.przegladarka-wlaczona", tak))], ikona="web-browser-symbolic")
        jest = os.path.isdir(DOM + "/orca"); plik = w.UST + "/orca-stan.txt"; pob = p("pgrep", "-f", "orka instaluj")[0] == 0
        def patrz():
            if os.path.isdir(DOM + "/orca") and p("pgrep", "-f", "orka instaluj")[0]: self.otworz("dodatki")
            else: k.opis.set_text(czytaj(plik))
        def orka(b):
            if jest:
                if self.pytanie(t("Remove OrcaSlicer? Your profiles will be kept.", "Usunąć OrcaSlicera? Profile zostaną zachowane."), t("Remove", "Usuń")): p("orka", "usun"); self.otworz("dodatki")
                return
            b.set_sensitive(False); subprocess.Popen(["orka", "instaluj"], start_new_session=True, stdout=subprocess.DEVNULL); self.co_chwile(patrz, 900)
        b = guzik(t("Remove", "Usuń") if jest else t("Install", "Zainstaluj"), orka, not jest); b.set_sensitive(not pob); k = self.karta("OrcaSlicer", czytaj(plik) if jest or pob else t("Slice models and send them to the printer. Requires 1 GB of disk space and 4 GB of RAM", "Krojenie modeli i wysyłanie na drukarkę. Wymaga 1 GB miejsca i 4 GB RAM"), prawa=[b], ikona="applications-engineering-symbolic"); pob and self.co_chwile(patrz, 900)
        if jest: self.karta("Orca Sync", t(f"Receives profiles from OrcaSlicer on other computers. Changes made here are moved back with a ZIP file. Address for the other computers: {socket.gethostname()}.local", f"Odbiera profile z Orki na innych komputerach. Zmiany zrobione tutaj przeniesiesz z powrotem plikiem ZIP. Adres dla tamtych komputerów: {socket.gethostname()}.local"), prawa=[self.przelacznik(os.path.exists(DOM + "/.dodatek-orca-sync"), lambda tak: self.znacznik("/.dodatek-orca-sync", tak))], ikona="emblem-synchronizing-symbolic")
        def paczka(co):
            """Schowany program orka-paczka: całe ustawienia Orki w jednym ZIP-ie, na dysku USB albo w Pobranych."""
            os.makedirs(DOM + "/Pobrane", exist_ok=True); miejsca = [m for m in sorted(glob.glob("/media/cranberry/*")) if os.path.ismount(m)] + [DOM + "/Pobrane", DOM]; env = dict(os.environ, ORCA_PACZKA_JEZYK=w.JEZYK)
            if co == "rozpakuj":
                z = max((f for m in miejsca for f in glob.glob(glob.escape(m) + "/orca-*.zip") if "/orca-przed-zmiana-" not in f), key=os.path.getmtime, default=None)
                if not z: self.info(t("No package found. Copy orca-ustawienia-....zip to a USB drive or to Downloads", "Nie znaleziono paczki. Skopiuj plik orca-ustawienia-....zip na dysk USB albo do Pobranych")); return
                if not self.pytanie(t(f"Replace OrcaSlicer settings with {os.path.basename(z)}?\n\nOrcaSlicer will be closed. The current settings will be backed up.", f"Zastąpić ustawienia Orki paczką {os.path.basename(z)}?\n\nOrka zostanie zamknięta. Powstanie kopia obecnych ustawień."), t("Replace", "Zastąp")): return
            else:
                if not self.pytanie(t("Pack all OrcaSlicer settings?\n\nOrcaSlicer will be closed. The file may contain printer passwords.", "Spakować wszystkie ustawienia Orki?\n\nOrka zostanie zamknięta. W pliku mogą być hasła do drukarek."), t("Pack", "Spakuj")): return
                kat = next(m for m in miejsca if m == DOM or os.access(m, os.W_OK)); z = f"{kat}/orca-ustawienia-{time.strftime('%Y-%m-%d-%H%M%S')}.zip"
            def rob():
                p("pkill", "-f", "/bin/orca-slicer"); time.sleep(2); r = subprocess.run(["/usr/local/bin/orka-paczka", co, z, "--tak"], capture_output=True, text=True, env=env, timeout=300); return (r.stdout + r.stderr).strip()
            self.w_tle(rob, lambda r: self.info(str(r)))
        if jest: self.karta(t("Transfer OrcaSlicer settings", "Przenoszenie ustawień Orki"), t("Everything in one ZIP file, on a USB drive or in Downloads", "Wszystko w jednym pliku ZIP, na dysku USB albo w Pobranych"), prawa=[guzik(t("Pack", "Spakuj"), lambda _b: paczka("spakuj")), guzik(t("Load", "Wczytaj"), lambda _b: paczka("rozpakuj"))], ikona="package-x-generic-symbolic")
        def kamera(tak): p("systemctl", "start" if tak else "stop", "kamera"); self.znacznik("/.dodatek-kamera", tak)
        self.karta(t("USB camera in this computer", "Kamera USB w tym komputerze"), t("USB camera view in the web interface, visible to your whole network", "Obraz z kamery USB na stronie drukarki, widoczny w całej sieci"), prawa=[self.przelacznik(dziala("kamera"), kamera)], ikona="camera-video-symbolic")
        self.karta(t("Camera tab", "Zakładka Kamera"), t("View from the printer's camera. Reconnects by itself", "Podgląd z kamery drukarki. Sam wznawia obraz"), prawa=[self.przelacznik(os.path.exists(DOM + "/.dodatek-podglad"), lambda tak: self.znacznik("/.dodatek-podglad", tak))], ikona="camera-web-symbolic")
        self.karta(t("Process manager", "Menedżer procesów"), t("CPU and memory usage", "Użycie procesora i pamięci"), prawa=[self.przelacznik(os.path.exists(DOM + "/.dodatek-procesy"), lambda tak: self.znacznik("/.dodatek-procesy", tak))], ikona="view-list-symbolic")
        self.karta(t("Developer tools", "Narzędzia programisty"), t("Terminal, logs and services", "Terminal, dzienniki i usługi"), prawa=[self.przelacznik(os.path.exists(DOM + "/.dodatek-programista"), lambda tak: self.znacznik("/.dodatek-programista", tak))], ikona="utilities-terminal-symbolic")

    # --- dostęp zdalny; zmiany chroni PIN
    def h(self, *a, wejscie=""): return root("/usr/local/sbin/haslo-ssh", *a, wejscie=wejscie + "\n")
    def nowy_pin(self):
        n = self.wpisz(t("Create a PIN for security settings", "Ustaw PIN do ustawień zabezpieczeń"), t("4 to 8 digits", "4 do 8 cyfr"), True)
        if n is None: return False
        k, x = self.h("pin-ustaw", wejscie=n); self.info(x); return k == 0
    def pin(self):
        if self.h("pin-jest")[0]: return self.nowy_pin()
        n = self.wpisz(t("Enter PIN", "Wpisz PIN"), "PIN", True)
        if n is None: return False
        if self.h("pin-sprawdz", wejscie=n)[0]: self.info(t("Incorrect PIN", "Nieprawidłowy PIN")); return False
        return True

    def ssh(self):
        s = self.h("stan")[1]; adres = f"ssh drukarka@{socket.gethostname()}.local"
        opis, kl = {"haslo": (adres, "dobrze"), "bez-hasla": (t(f"No password required · {adres}", f"Bez hasła · {adres}"), "uwaga"), "brak-hasla": (t("Set a password to connect", "Ustaw hasło, aby się połączyć"), "uwaga")}.get(s, (t("Off", "Wyłączone"), "cien"))
        def zmien(tak):
            if self.pin(): self.h("wlacz" if tak else "wylacz")
            GLib.idle_add(lambda: self.otworz("ssh") and False)
        sw = Gtk.Switch(active=s != "wylaczone"); sw.connect("notify::active", lambda x, _p: zmien(x.get_active())); self.karta("SSH", opis, kl, prawa=[sw], ikona="network-server-symbolic")
        def haslo(_b):
            if not self.pin(): return
            x = self.wpisz(t("New SSH password", "Nowe hasło SSH"), t("At least 8 characters", "Co najmniej 8 znaków"))
            if x is not None: k, o = self.h("ustaw", wejscie=x); self.info(o if k else t(f"New password: {x}\n\nWrite it down. It cannot be displayed again, but you can set a new one here at any time.", f"Nowe hasło: {x}\n\nZapisz je. Nie można go później wyświetlić, ale zawsze możesz tu ustawić nowe.")); self.otworz("ssh")
        self.karta(t("Password", "Hasło"), t("Stored encrypted and cannot be displayed. Set a new one if you forget it", "Przechowywane w postaci zaszyfrowanej, bez możliwości podglądu. Jeśli zapomnisz, ustaw nowe"), prawa=[guzik(t("Change", "Zmień"), haslo)], ikona="dialog-password-symbolic")
        def bez(_b):
            if self.pytanie(t("Turn off the SSH password?\n\nWarning: anyone on your network will be able to take over this computer and control the printer, including its heaters. Connections from the internet remain blocked.", "Wyłączyć hasło SSH?\n\nUwaga: każdy w Twojej sieci będzie mógł przejąć ten komputer i sterować drukarką, także grzaniem. Połączenia z internetu pozostaną zablokowane."), t("Turn off", "Wyłącz")) and self.pin(): self.h("bez-hasla"); self.otworz("ssh")
        if s != "bez-hasla": self.karta(t("Sign in without password", "Logowanie bez hasła"), t("Local network only. Not recommended", "Tylko z sieci lokalnej. Niezalecane"), prawa=[guzik(t("Turn on", "Włącz"), bez)], ikona="dialog-warning-symbolic")
        self.karta("PIN", t("Required to change these settings", "Wymagany do zmiany tych ustawień"), prawa=[guzik(t("Change", "Zmień"), lambda _b: self.pin() and self.nowy_pin())], ikona="system-lock-screen-symbolic")

    # --- system
    def usluga(self, b, nazwa, plik, k):
        b.set_sensitive(False); k.opis.set_text(t("Please wait...", "Proszę czekać...")); k.opis.show()
        self.w_tle(lambda: subprocess.run(["systemctl", "start", nazwa], capture_output=True), lambda _r: self.otworz("system")); self.co_chwile(lambda: k.opis.set_text(czytaj(plik) or t("Please wait...", "Proszę czekać...")))

    def system(self):
        f = "/run/cranberry/aktualizacja.txt"; jest = czytaj("/var/lib/cranberry/dostepna"); prawa = [guzik(t("Check", "Sprawdź"), lambda b: self.usluga(b, "aktualizacja-sprawdz", f, k), not jest)]
        if czytaj("/var/lib/cranberry/poprzednia"): prawa.insert(0, guzik(t("Previous version", "Poprzednia wersja"), lambda b: self.pytanie(t("Go back to the previous version?", "Wrócić do poprzedniej wersji?"), t("Go back", "Wróć")) and self.usluga(b, "aktualizacja-cofnij", f, k)))
        if jest: prawa = [guzik(t(f"Install {jest}", f"Zainstaluj {jest}"), lambda b: self.usluga(b, "aktualizacja-instaluj", f, k), True)]
        k = self.karta(czytaj("/etc/drukarka/wersja", "Cranberry OS"), czytaj(f) or t("Updates are checked daily and installed only when you choose to", "Aktualizacje są sprawdzane codziennie, a instalowane tylko po Twojej zgodzie"), prawa=prawa, ikona="software-update-available-symbolic")
        n = w.wczytaj_json("/run/cranberry/naprawa.json", {}); uw = n.get("uwagi", []); zr = n.get("zrobione", [])
        k2 = self.karta(t("Diagnostics and repair", "Diagnostyka i naprawa"), "\n".join(uw + zr) or (t(f"No problems found · {n['kiedy']}", f"Nie znaleziono problemów · {n['kiedy']}") if n else t("Runs automatically every 10 minutes", "Działa automatycznie co 10 minut")), "uwaga" if uw else "dobrze" if n else "cien", prawa=[guzik(t("Run", "Uruchom"), lambda b: self.usluga(b, "napraw", "/dev/null", k2))], ikona="applications-utilities-symbolic")
        s = w.wczytaj_json("/var/lib/cranberry/sprzet.json", {}); m = {x.split(":")[0]: int(x.split()[1]) // 1024 for x in czytaj("/proc/meminfo").splitlines() if x.split()[1].isdigit()}; razem, widac = s.get("ram_zainstalowany_mb") or 0, m.get("MemTotal", 0)
        c = next((int(czytaj(os.path.dirname(x) + "/temp1_input", "0")) // 1000 for x in glob.glob("/sys/class/hwmon/hwmon*/name") if czytaj(x) in ("k10temp", "coretemp", "zenpower", "cpu_thermal")), None)
        ram = (f"{razem / 1024:.0f} GB" + (t(f" ({widac / 1024:.1f} GB usable, the rest is reserved for graphics and firmware)", f" ({widac / 1024:.1f} GB dostępne, resztę rezerwują karta graficzna i płyta główna)".replace(".", ",", 1)) if razem - widac > 300 else "")) if razem >= widac else f"{widac / 1024:.1f} GB"
        for a, b in ((t("Computer", "Komputer"), s.get("komputer")), (t("Processor", "Procesor"), f"{s.get('procesor', '')} · {t('cores', 'rdzenie')}: {s.get('rdzenie', '?')}" + (f" · {c}°C" if c else "")), (t("Memory", "Pamięć RAM"), ram), (t("Startup", "Uruchamianie"), czytaj("/var/lib/cranberry/start.txt", t("Standard boot", "Start standardowy")))): self.karta(a, b or t("Unknown", "Nieznany"))


GLib.set_prgname("ustawienia-cranberry"); Ustawienia(); Gtk.main()

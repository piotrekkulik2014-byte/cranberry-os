#!/usr/bin/python3
"""Pasek systemowy: zakładki z aplikacjami i szybkie ustawienia. Aplikacja to jeden plik w /etc/drukarka/aplikacje."""
import configparser, glob, json, os, re, shlex, signal, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wspolne as w_, druk, urzadzenia
t = w_.t
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("Wnck", "3.0"); gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk, Pango, Wnck  # noqa

WYS = int(os.environ.get("PASEK", "44")); DOM = os.path.expanduser("~")
MIEJSCA = ("/etc/drukarka/aplikacje/*.conf", w_.UST + "/aplikacje/*.conf")
CSS = b"""
window{background:#0f0c11} label{color:#f3e9ee;font:600 15px 'Noto Sans'}
button{background:none;border:none;border-radius:0;box-shadow:none;text-shadow:none;padding:0 18px;min-height:30px;color:#f3e9ee}
button:active{background:#33283a} .wybrana{background:#221a27;box-shadow:inset 0 -3px #d8315b} .maly{padding:0 14px} .uwaga{background:#d8315b;border-radius:16px;margin:6px 10px;padding:0 16px;min-height:0}
.panel{background:#221a27;padding:18px} .panel label{font-size:16px} .panel button{background:#33283a;border-radius:14px;min-height:52px;margin-top:6px} .panel button.tak{background:#d8315b} .tak label,.uwaga label{color:white} .panel .opis{color:#a18fa8;font-weight:400;font-size:15px} button image{color:#f3e9ee} .panel image{color:#a18fa8}
scale{min-width:260px;min-height:44px} scale trough{background:#3d3046;min-height:10px;border:none;border-radius:5px} scale highlight{background:#d8315b;border:none;border-radius:5px} scale slider{background:white;min-width:28px;min-height:28px;margin:-10px;border:none;border-radius:14px;box-shadow:none}
messagedialog label{color:#f3e9ee} messagedialog,messagedialog box{background:#221a27} messagedialog button{background:#33283a;border-radius:8px;margin:6px;min-height:48px}
"""


def cicho(*p):
    try: return subprocess.run(p, capture_output=True, text=True, timeout=8).stdout
    except (OSError, subprocess.TimeoutExpired): return ""


def glosnosc(ile=None):
    if ile is not None: cicho("amixer", "-q", "-M", "sset", "Master", f"{ile}%", "unmute")
    m = re.search(r"\[(\d+)%\]", cicho("amixer", "-M", "sget", "Master")); return int(m[1]) if m else None


def jasnosc(ile=None):
    k = sorted(glob.glob("/sys/class/backlight/*"))
    try:
        maks = int(open(k[0] + "/max_brightness").read())
        if ile is not None: open(k[0] + "/brightness", "w").write(str(max(1, maks * ile // 100)))
        return int(open(k[0] + "/brightness").read()) * 100 // maks
    except (IndexError, OSError, ValueError): return None


def pamiec(pid):
    """Ile MB zajmuje program razem z procesami, które uruchomił. Bez bibliotek wspólnych z innymi."""
    rodzice, mb = {}, {}
    for x in filter(str.isdigit, os.listdir("/proc")):
        try: rodzice[int(x)] = int(open(f"/proc/{x}/stat").read().rpartition(")")[2].split()[1]); z = open(f"/proc/{x}/statm").read().split(); mb[int(x)] = (int(z[1]) - int(z[2])) * 4096 / 1048576
        except (OSError, IndexError, ValueError): pass
    nasze = {pid}
    while True:
        wiecej = {p for p, r in rodzice.items() if r in nasze} - nasze
        if not wiecej: return round(sum(mb.get(p, 0) for p in nasze))
        nasze |= wiecej


class Aplikacja:
    def __init__(self, plik):
        c = configparser.ConfigParser(interpolation=None); c.read(plik, "utf-8"); a = c["aplikacja"]
        self.nazwa, self.polecenie, self.klasa = a.get("nazwa_en", a["nazwa"]) if w_.JEZYK == "en" else a["nazwa"], a["polecenie"], a["klasa"].lower()
        self.gdy = os.path.expanduser(a.get("gdy", "")); self.ukryta = a.getboolean("ukryta", False)
        self.start = a.getboolean("start", False); self.proces = None; self.kiedy = 0


def lista_aplikacji():
    """Zakładki do pokazania. Zepsuty plik jest pomijany, zamiast wywracać cały pasek."""
    wynik = []
    for f in sorted((f for m in MIEJSCA for f in glob.glob(m)), key=os.path.basename):
        try: a = Aplikacja(f)
        except (configparser.Error, KeyError, ValueError, UnicodeDecodeError) as e: print(f"{f}: {e}"); continue
        if not a.gdy or os.path.exists(a.gdy): wynik.append((os.path.basename(f), a))
    return wynik


class Pasek(Gtk.Window):
    def __init__(self):
        super().__init__(title="pasek", type_hint=Gdk.WindowTypeHint.DOCK)
        self.ekran = Wnck.Screen.get_default(); self.ekran.force_update()
        p = Gtk.CssProvider(); p.load_from_data(w_.kolory(CSS)); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 800)
        self.szer, self.wys = Gdk.Screen.get_default().get_width(), Gdk.Screen.get_default().get_height()
        self.set_default_size(self.szer, WYS); self.set_resizable(False); self.set_accept_focus(False); self.move(0, 0)
        rzad = Gtk.Box(); self.add(rzad); self.przyciski = {}; self.klaw = self.panel = None
        self.zakladki = Gtk.Box(); rzad.pack_start(self.zakladki, False, False, 0); self.aplikacje, self.znane = [], {}; self.uloz_zakladki()
        rzad.pack_end(self.przycisk("system-shutdown-symbolic", self.zasilanie, "maly"), False, False, 0)
        self.zegar = Gtk.Label(); rzad.pack_end(self.zegar, False, False, 14)
        rzad.pack_end(self.przycisk("emblem-system-symbolic", self.ustawienia, "maly"), False, False, 0)
        self.uwaga = self.przycisk("", lambda *_: self.pokaz_ustawienia(), "uwaga"); rzad.pack_end(self.uwaga, False, False, 0)
        rzad.pack_end(self.przycisk("input-keyboard-symbolic", self.klawiatura, "maly"), False, False, 0)
        self.postep = self.przycisk("", self.do_klippera, "maly"); rzad.pack_end(self.postep, False, False, 0)
        self.connect("realize", self.miejsce); self.show_all(); self.postep.hide()
        self.ekran.connect("window-opened", lambda _e, w: self.nowe_okno(w)); self.zakryte = {}
        for w in self.ekran.get_windows(): self.nowe_okno(w)
        self.ekran.connect("active-window-changed", lambda *_: GLib.idle_add(self.odswiez))
        GLib.timeout_add(1000, self.takt); self.takt()
        for a in self.aplikacje:
            if a.start: self.pokaz(a); break
        self.wiad, self.nr_wiad, self.gotowy = None, 0, time.monotonic(); urzadzenia.pilnuj(lambda *a: GLib.idle_add(self.urzadzenie, *a)); subprocess.Popen(["sudo", "-n", "/usr/local/sbin/dysk-usb", "znane"])
        druk.Pilnuj(lambda s: GLib.idle_add(self.pokaz_postep, s), lambda *z: GLib.idle_add(self.o_druku, *z)).start()

    def uloz_zakladki(self):
        """Dodaje i usuwa zakładki, gdy pojawi się nowa aplikacja, na przykład Orca."""
        teraz = lista_aplikacji()
        if [n for n, _a in teraz] == list(self.znane): return
        self.znane = {n: self.znane.get(n) or a for n, a in teraz}; self.aplikacje = list(self.znane.values())
        for b in self.zakladki.get_children(): self.zakladki.remove(b)
        self.przyciski = {}
        for a in self.aplikacje:
            if a.ukryta: continue
            b = self.przycisk(a.nazwa, lambda _b, a=a: self.pokaz(a)); a.start or self.przytrzymanie(b, a); self.zakladki.pack_start(b, False, False, 0); self.przyciski[a] = b
        self.zakladki.show_all(); self.odswiez()

    def przytrzymanie(self, b, a):
        """Przytrzymanie zakładki albo prawy przycisk myszy: propozycja zamknięcia aplikacji, żeby zwolnić pamięć."""
        g = b.gest = Gtk.GestureLongPress.new(b); g.set_propagation_phase(Gtk.PropagationPhase.CAPTURE); g.connect("pressed", lambda g, *_: (g.set_state(Gtk.EventSequenceState.CLAIMED), self.czy_zamknac(a)))
        b.connect("button-press-event", lambda _b, e: e.button == 3 and (self.czy_zamknac(a) or True))

    def czy_zamknac(self, a):
        o = self.okna(a)
        if not o: self.wiadomosc(a.nazwa, t("Not running", "Nie jest uruchomiona"), "window-close-symbolic"); return
        def zamknij(*_):  # prosimy okno o zamknięcie, więc Orca zdąży zapytać o niezapisany projekt
            self.zamknij_wiadomosc(self.nr_wiad); self.pokaz(a); czas = GdkX11.x11_get_server_time(self.get_window())
            for w in self.okna(a): w.close(czas)
            GLib.timeout_add(1500, lambda: not self.okna(a) and self.do_klippera() and False)
        self.wiadomosc(a.nazwa, t(f"Uses {pamiec(o[0].get_pid())} MB of memory", f"Zajmuje {pamiec(o[0].get_pid())} MB pamięci"), "window-close-symbolic", (t("Close", "Zamknij"), zamknij), 10)

    def do_klippera(self, *_):
        for a in self.aplikacje:
            if a.start: self.pokaz(a); break

    def pokaz_postep(self, s): self.postep.get_child().set_text(s); self.postep.set_visible(bool(s)); return False

    def o_druku(self, tytul, opis, czeka): self.wiadomosc(tytul, opis, "printer-symbolic", ile=43200 if czeka else 8); return False

    def pokaz_ustawienia(self, *_):
        if self.panel: self.panel.destroy(); self.panel = None
        for n, a in self.znane.items():
            if n.startswith("90-"): self.pokaz(a)

    def komunikat(self):
        """Krótka informacja na pasku: naprawa, zgubiona drukarka albo aktualizacja."""
        for d in w_.wczytaj_json(w_.STAN, []):
            if d.get("stan") == "szukam": return t(f"Searching: {d['nazwa']}", f"Szukam: {d['nazwa']}")
        n = w_.wczytaj_json("/run/cranberry/naprawa.json", {})
        if n.get("uwagi"): return t("Attention", "Uwaga")
        if os.path.exists("/var/lib/cranberry/dostepna"): return t("Update", "Aktualizacja")
        return ""

    def urzadzenie(self, co, rodzaj, nazwa, sciezka):
        """Wiadomość o podłączonym albo odłączonym sprzęcie. Dysk pokazujemy dopiero, gdy wiadomo, co na nim jest."""
        n, ikona = urzadzenia.RODZAJE[rodzaj]
        if co == "remove": rodzaj == "dysk" and subprocess.Popen(["sudo", "-n", "/usr/local/sbin/dysk-usb", "sprzataj"]); self.wiadomosc(t(f"{n} disconnected", f"Odłączono: {n}"), nazwa, ikona)
        elif co == "dysk":
            d = next((x for x in json.loads(cicho("sudo", "-n", "/usr/local/sbin/dysk-usb", "lista") or "[]") if x["dysk"] == sciezka), None)
            if not d: return False
            if d["zawsze"]: self.wiadomosc(t("USB drive connected", "Podłączono dysk USB"), cicho("sudo", "-n", "/usr/local/sbin/dysk-usb", "podlacz", sciezka).strip(), ikona); return False
            def uzyj(*_): self.wiadomosc(d["nazwa"], cicho("sudo", "-n", "/usr/local/sbin/dysk-usb", "podlacz", sciezka).strip(), ikona)
            self.wiadomosc(t("USB drive connected", "Podłączono dysk USB"), f"{d['nazwa']} · {max(1, d["rozmiar"] // 10**6)} MB" if d["rozmiar"] < 1e9 else f"{d["nazwa"]} · {d["rozmiar"] / 1e9:.0f} GB", ikona, (t("Use for print files", "Użyj na pliki do druku"), uzyj), 20)
        elif rodzaj != "dysk": self.wiadomosc(t(f"{n} connected", f"Podłączono: {n}"), nazwa, ikona)
        return False

    def wiadomosc(self, tytul, opis, ikona, guzik=None, ile=5):
        if self.wiad: self.wiad.destroy()
        self.wiad = o = Gtk.Window(title="wiadomosc", type_hint=Gdk.WindowTypeHint.DOCK); o.set_accept_focus(False); o.set_default_size(400, 10); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); b.get_style_context().add_class("panel"); o.add(b); r = Gtk.Box(spacing=16); b.pack_start(r, False, False, 0)
        r.pack_start(Gtk.Image.new_from_icon_name(ikona, Gtk.IconSize.DND), False, False, 0); l = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); r.pack_start(l, True, True, 0); l.pack_start(Gtk.Label(label=tytul, xalign=0), False, False, 0); e = Gtk.Label(label=opis, xalign=0, wrap=True, max_width_chars=36); e.get_style_context().add_class("opis"); opis and l.pack_start(e, False, False, 0)
        if guzik: g = self.przycisk(guzik[0], guzik[1], "tak"); b.pack_start(g, False, False, 6)
        o.connect("button-press-event", lambda *_: self.zamknij_wiadomosc(self.nr_wiad)); self.nr_wiad += 1; nr = self.nr_wiad
        o.show_all(); o.move(self.szer - 408, WYS + 8); GLib.idle_add(lambda: (o.resize(400, 1), o.get_window()) and o.move(self.szer - o.get_allocated_width() - 8, WYS + 8) and False); GLib.timeout_add_seconds(ile, lambda: self.zamknij_wiadomosc(nr))

    def zamknij_wiadomosc(self, nr):
        if self.wiad and nr == self.nr_wiad: self.wiad.destroy(); self.wiad = None
        return False

    def przycisk(self, napis, co, klasa=None):
        b = Gtk.Button(); b.add(Gtk.Image.new_from_icon_name(napis, Gtk.IconSize.LARGE_TOOLBAR) if napis.endswith("-symbolic") else Gtk.Label(label=napis))
        b.set_can_focus(False); b.connect("clicked", co)
        if klasa: b.get_style_context().add_class(klasa)
        return b

    def miejsce(self, *_):
        """Rezerwuje górę ekranu, żeby aplikacje nie wchodziły pod pasek."""
        x = hex(self.get_window().get_xid())
        cicho("xprop", "-id", x, "-f", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL", f"0,0,{WYS},0,0,0,0,0,0,{self.szer - 1},0,0")
        cicho("xprop", "-id", x, "-f", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", f"0,0,{WYS},0")

    def nowe_okno(self, w):
        GLib.idle_add(self.odswiez); typ = w.get_window_type()
        if typ == Wnck.WindowType.DIALOG: w.connect("geometry-changed", self.na_srodek); self.na_srodek(w)
        elif typ == Wnck.WindowType.NORMAL and "orca" in (w.get_class_group_name() or "").lower(): self.zakryj(w)

    def na_srodek(self, w):
        """Małe okienka rosną już po otwarciu, więc pilnujemy, żeby zostały na środku i w całości na ekranie."""
        (x, y, sz, wy), k = w.get_geometry(), w.get_client_window_geometry(); nx, ny = max(0, (self.szer - sz) // 2), WYS + max(0, (self.wys - WYS - wy) // 2)
        if abs(x - nx) > 2 or abs(y - ny) > 2: w.set_geometry(Wnck.WindowGravity.NORTHWEST, Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y, nx - (k[0] - x), ny - (k[1] - y), sz, wy)

    def zakryj(self, w):
        """Orca sama rysuje przyciski okna (ikony usuwa polecenie orka). Niewidoczna nakładka zabiera kliknięcia w tym miejscu, razem z przesuwaniem okna."""
        d = Gdk.Display.get_default(); d.error_trap_push() if hasattr(d, "error_trap_push") else Gdk.error_trap_push()
        try:
            rodzic = GdkX11.X11Window.foreign_new_for_display(d, w.get_xid()); a = Gdk.WindowAttr()
            a.window_type, a.wclass, a.x, a.y, a.width, a.height = Gdk.WindowType.CHILD, Gdk.WindowWindowClass.INPUT_ONLY, 480, 0, self.szer - 480, 33
            a.event_mask = Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
            o = Gdk.Window.new(rodzic, a, Gdk.WindowAttributesType.X | Gdk.WindowAttributesType.Y); o.show(); o.raise_(); self.zakryte = {w.get_xid(): o}
        except (TypeError, AttributeError) as e: print("zakryj:", e)
        finally: d.error_trap_pop_ignored() if hasattr(d, "error_trap_pop_ignored") else Gdk.error_trap_pop_ignored()

    def okna(self, a):
        return [w for w in self.ekran.get_windows() if a.klasa in (w.get_class_group_name() or "").lower() or a.klasa in (w.get_class_instance_name() or "").lower()]

    def uruchom(self, a): a.proces = subprocess.Popen(shlex.split(a.polecenie), start_new_session=True); a.kiedy = time.time()

    def pokaz(self, a):
        w = self.okna(a)
        if w: w[-1].activate(max(Gtk.get_current_event_time(), GdkX11.x11_get_server_time(self.get_window()) if self.get_window() else 0))
        elif not (a.proces and a.proces.poll() is None and time.time() - a.kiedy < 30): self.uruchom(a)
        self.zaznacz(a)

    def zaznacz(self, a):
        for x, b in self.przyciski.items(): (b.get_style_context().add_class if x is a else b.get_style_context().remove_class)("wybrana")

    def odswiez(self):
        w = self.ekran.get_active_window()
        for a in self.aplikacje:
            if w and w in self.okna(a): self.zaznacz(a)
        return False

    def takt(self):
        self.zegar.set_text(time.strftime("%H:%M")); self.uloz_zakladki()
        t = self.komunikat(); self.uwaga.get_child().set_text(t); self.uwaga.set_visible(bool(t))
        for w in self.ekran.get_windows():
            if w.get_window_type() == Wnck.WindowType.DIALOG: self.na_srodek(w)
        for a in self.aplikacje:  # aplikacja startowa ma działać zawsze
            skonczona = a.proces and a.proces.poll() is not None  # poll sprząta też po zamkniętych aplikacjach
            if a.start and skonczona and time.time() - a.kiedy > 5: self.uruchom(a)
        return True

    def klawiatura(self, *_):
        if self.klaw and self.klaw.poll() is None: self.klaw.terminate(); self.klaw = None; return
        h = max(220, self.wys // 3); self.klaw = subprocess.Popen(["onboard", "--layout=Phone", "--theme=Nightshade", f"--size={self.szer}x{h}", "-x", "0", "-y", str(self.wys - h)])

    def ustawienia(self, *_):
        if self.panel: self.panel.destroy(); self.panel = None; return
        self.panel = o = Gtk.Window(title="ustawienia", type_hint=Gdk.WindowTypeHint.DOCK); o.set_accept_focus(False); o.set_default_size(420, 10); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); b.get_style_context().add_class("panel"); o.add(b)
        for nazwa, f, brak in ((t("Volume", "Głośność"), glosnosc, t("Sound card not detected", "Nie wykryto karty dźwiękowej")), (t("Brightness", "Jasność"), jasnosc, None)):
            w = f()
            if w is None and not brak: continue
            r = Gtk.Box(spacing=16); r.pack_start(Gtk.Label(label=nazwa if w is not None else brak, xalign=0), False, False, 0); b.pack_start(r, False, False, 0)
            if w is None: continue
            s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0 if f is glosnosc else 5, 100, 5); s.set_draw_value(False); s.set_value(w); s.czeka = 0
            def zmiana(s, f=f):  # ustaw dopiero, gdy palec na chwilę się zatrzyma
                if s.czeka: GLib.source_remove(s.czeka)
                def ustaw(): s.czeka = 0; f(int(s.get_value())); return False
                s.czeka = GLib.timeout_add(120, ustaw)
            s.connect("value-changed", zmiana); r.pack_end(s, True, True, 0)
        b.pack_end(self.przycisk(t("All settings", "Wszystkie ustawienia"), self.pokaz_ustawienia), False, False, 0)
        c = self.przycisk(t("Quiet mode", "Tryb cichy"), self.cichy); b.pack_start(c, False, False, 0)
        if subprocess.run(["systemctl", "is-active", "-q", "tryb-cichy"]).returncode == 0: c.get_style_context().add_class("tak")
        o.show_all(); o.move(self.szer - o.get_size()[0] - 8, WYS + 8); o.connect("realize", lambda *_: None)
        GLib.idle_add(lambda: o.move(self.szer - o.get_allocated_width() - 8, WYS + 8) or False)

    def cichy(self, b):
        tak = not b.get_style_context().has_class("tak"); cicho("systemctl", "start" if tak else "stop", "tryb-cichy"); z = DOM + "/.dodatek-tryb-cichy"
        if tak: open(z, "w").close(); b.get_style_context().add_class("tak")
        else:
            b.get_style_context().remove_class("tak")
            if os.path.exists(z): os.remove(z)

    def drukuje(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:7125/printer/objects/query?print_stats", timeout=2) as r: return json.load(r)["result"]["status"]["print_stats"]["state"] in ("printing", "paused")
        except Exception: return False

    def zasilanie(self, *_):
        d = Gtk.MessageDialog(text=t("Printing in progress. Turning off will stop it.", "Trwa wydruk. Wyłączenie go przerwie.") if self.drukuje() else t("Power", "Zasilanie")); d.set_keep_above(True); d.set_position(Gtk.WindowPosition.CENTER)
        for n, (napis, _p) in enumerate(OPCJE): d.add_button(napis, n + 1)
        d.add_button(t("Cancel", "Anuluj"), 0); w = d.run(); d.destroy()
        if w > 0: subprocess.Popen(["systemctl", OPCJE[w - 1][1]])


OPCJE = [(t("Shut down", "Wyłącz"), "poweroff"), (t("Restart", "Uruchom ponownie"), "reboot")]
signal.signal(signal.SIGINT, signal.SIG_DFL); GLib.set_prgname("pasek"); Pasek(); Gtk.main()

#!/usr/bin/python3
"""Pasek systemowy: zakładki z aplikacjami i szybkie ustawienia. Aplikacja to jeden plik w /etc/drukarka/aplikacje."""
import configparser, glob, json, os, re, shlex, signal, subprocess, time, urllib.request
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("Wnck", "3.0"); gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk, Wnck  # noqa

WYS = int(os.environ.get("PASEK", "44")); DOM = os.path.expanduser("~")
CSS = b"""
window{background:#0f0c11} label{color:#f3e9ee;font:600 15px 'Noto Sans'}
button{background:none;border:none;border-radius:0;box-shadow:none;text-shadow:none;padding:0 18px;min-height:30px;color:#f3e9ee}
button:active{background:#33283a} .wybrana{background:#221a27;box-shadow:inset 0 -3px #d8315b} .maly{padding:0 14px}
.panel{background:#221a27;padding:18px} .panel label{font-size:16px} .panel button{background:#33283a;border-radius:14px;min-height:52px;margin-top:6px} .panel button.tak{background:#d8315b}
scale{min-width:260px;min-height:44px} scale trough{background:#3d3046;min-height:10px;border:none;border-radius:5px} scale highlight{background:#d8315b;border:none;border-radius:5px} scale slider{background:#fff;min-width:28px;min-height:28px;margin:-10px;border:none;border-radius:14px;box-shadow:none}
messagedialog{background:#221a27} messagedialog button{background:#33283a;border-radius:8px;margin:6px;min-height:48px}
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


class Aplikacja:
    def __init__(self, plik):
        c = configparser.ConfigParser(interpolation=None); c.read(plik, "utf-8"); a = c["aplikacja"]
        self.nazwa, self.polecenie, self.klasa = a["nazwa"], a["polecenie"], a["klasa"].lower()
        self.start = a.getboolean("start", False); self.proces = None; self.kiedy = 0


class Pasek(Gtk.Window):
    def __init__(self):
        super().__init__(title="pasek", type_hint=Gdk.WindowTypeHint.DOCK)
        self.ekran = Wnck.Screen.get_default(); self.ekran.force_update()
        p = Gtk.CssProvider(); p.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 800)
        self.szer, self.wys = Gdk.Screen.get_default().get_width(), Gdk.Screen.get_default().get_height()
        self.set_default_size(self.szer, WYS); self.set_resizable(False); self.set_accept_focus(False); self.move(0, 0)
        rzad = Gtk.Box(); self.add(rzad); self.przyciski = {}; self.klaw = self.panel = None
        self.aplikacje = [Aplikacja(f) for f in sorted(glob.glob("/etc/drukarka/aplikacje/*.conf"))]
        for a in self.aplikacje:
            b = self.przycisk(a.nazwa, lambda _b, a=a: self.pokaz(a)); rzad.pack_start(b, False, False, 0); self.przyciski[a] = b
        rzad.pack_end(self.przycisk("system-shutdown-symbolic", self.zasilanie, "maly"), False, False, 0)
        self.zegar = Gtk.Label(); rzad.pack_end(self.zegar, False, False, 14)
        rzad.pack_end(self.przycisk("emblem-system-symbolic", self.ustawienia, "maly"), False, False, 0)
        rzad.pack_end(self.przycisk("input-keyboard-symbolic", self.klawiatura, "maly"), False, False, 0)
        self.connect("realize", self.miejsce); self.show_all()
        self.ekran.connect("window-opened", lambda *_: GLib.idle_add(self.odswiez)); self.ekran.connect("active-window-changed", lambda *_: GLib.idle_add(self.odswiez))
        GLib.timeout_add(1000, self.takt); self.takt()
        for a in self.aplikacje:
            if a.start: self.pokaz(a); break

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
        self.zegar.set_text(time.strftime("%H:%M"))
        for a in self.aplikacje:  # aplikacja startowa ma działać zawsze
            if a.start and a.proces and a.proces.poll() is not None and time.time() - a.kiedy > 5: self.uruchom(a)
        return True

    def klawiatura(self, *_):
        if self.klaw and self.klaw.poll() is None: self.klaw.terminate(); self.klaw = None; return
        h = max(220, self.wys // 3); self.klaw = subprocess.Popen(["onboard", "--layout=Phone", "--theme=Nightshade", f"--size={self.szer}x{h}", "-x", "0", "-y", str(self.wys - h)])

    def ustawienia(self, *_):
        if self.panel: self.panel.destroy(); self.panel = None; return
        self.panel = o = Gtk.Window(title="ustawienia", type_hint=Gdk.WindowTypeHint.DOCK); o.set_accept_focus(False); o.set_default_size(420, 10); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); b.get_style_context().add_class("panel"); o.add(b)
        for nazwa, f, brak in (("Dźwięk", glosnosc, "Nie widzę karty dźwiękowej"), ("Jasność", jasnosc, "Tego ekranu nie da się przyciemnić")):
            w = f(); r = Gtk.Box(spacing=16); r.pack_start(Gtk.Label(label=nazwa if w is not None else brak, xalign=0), False, False, 0); b.pack_start(r, False, False, 0)
            if w is None: continue
            s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0 if f is glosnosc else 5, 100, 5); s.set_draw_value(False); s.set_value(w); s.czeka = 0
            def zmiana(s, f=f):  # ustaw dopiero, gdy palec na chwilę się zatrzyma
                if s.czeka: GLib.source_remove(s.czeka)
                def ustaw(): s.czeka = 0; f(int(s.get_value())); return False
                s.czeka = GLib.timeout_add(120, ustaw)
            s.connect("value-changed", zmiana); r.pack_end(s, True, True, 0)
        c = self.przycisk("Tryb cichy", self.cichy); b.pack_start(c, False, False, 0)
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
        d = Gtk.MessageDialog(text=("Trwa wydruk! Wyłączenie go przerwie.\n\n" if self.drukuje() else "") + "Co zrobić?"); d.set_keep_above(True); d.set_position(Gtk.WindowPosition.CENTER)
        for n, (t, _p) in enumerate(OPCJE): d.add_button(t, n + 1)
        d.add_button("Anuluj", 0); w = d.run(); d.destroy()
        if w > 0: subprocess.Popen(["systemctl", OPCJE[w - 1][1]])


OPCJE = [("Wyłącz", "poweroff"), ("Uruchom ponownie", "reboot")]
signal.signal(signal.SIGINT, signal.SIG_DFL); GLib.set_prgname("pasek"); Pasek(); Gtk.main()

#!/usr/bin/python3
"""Podgląd z kamery drukarki. Gdy obraz się urwie, łączy się sam od nowa. Poza tą zakładką nic nie pobiera."""
import json, os, sys, threading, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wspolne as w
t = w.t
CISZA = 8  # po tylu sekundach bez nowego obrazu łączymy się od nowa


def adresy(ip, kamery):
    """Gdzie może być obraz: najpierw to, co podaje drukarka, potem typowe miejsca (Nebula i K1 mają port 8080)."""
    wynik = []
    for k in kamery:
        a = str((k or {}).get("stream_url") or "") if isinstance(k, dict) and k.get("enabled", True) else ""
        if a: a = urllib.parse.urljoin(f"http://{ip}/", a)
        u = urllib.parse.urlsplit(a)
        if u.scheme == "http" and u.hostname in (ip, "localhost", "127.0.0.1"): wynik.append(a.replace("//localhost", "//" + ip, 1).replace("//127.0.0.1", "//" + ip, 1))
    for a in (f"http://{ip}:8080/?action=stream", f"http://{ip}/webcam/?action=stream"):
        if a not in wynik: wynik.append(a)
    return wynik


def klatki(czytaj):
    """Wycina kolejne obrazy JPEG ze strumienia MJPEG. Zawsze oddaje najnowszy, starsze pomija."""
    d = b""
    while True:
        k = czytaj(65536)
        if not k: return
        d += k; kon = d.rfind(b"\xff\xd9")
        pocz = d.rfind(b"\xff\xd8\xff", 0, kon) if kon > 0 else -1
        if pocz >= 0: yield d[pocz:kon + 2]; d = d[kon + 2:]
        elif len(d) > 8_000_000: d = b""


class Zrodlo(threading.Thread):
    """Jedno połączenie z kamerą w osobnym wątku."""
    def __init__(self, d, obraz, wiadomosc): super().__init__(daemon=True); self.d, self.obraz, self.wiadomosc, self.koniec = d, obraz, wiadomosc, threading.Event()

    def run(self):
        proba = 0
        while not self.koniec.is_set():
            ip = next((x["ip"] for x in w.drukarki() if x["lokalny"] == self.d[1]), self.d[2])
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.d[1]}/server/webcams/list", timeout=4) as r: kam = json.loads(r.read(200_000))["result"]["webcams"]
            except Exception: kam = []
            bylo = False
            for a in adresy(ip, kam if isinstance(kam, list) else []):
                try:
                    with urllib.request.urlopen(a, timeout=CISZA) as r:
                        for j in klatki(r.read1):
                            if self.koniec.is_set(): return
                            bylo = True; proba = 0; self.obraz(j)
                except Exception: pass
                if bylo or self.koniec.is_set(): break
            if self.koniec.is_set(): return
            self.wiadomosc(t("Camera disconnected. Reconnecting…", "Obraz się urwał. Łączę ponownie…") if bylo else t("Camera not found. Check its USB cable. Trying again…", "Nie znaleziono kamery. Sprawdź jej kabel USB. Próbuję dalej…"))
            proba += 1; self.koniec.wait(min(15, 1 + 2 * proba))


def main():
    import signal
    import gi
    gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
    CSS = b"""window{background:#17131a} label{color:#f3e9ee;font:400 17px 'Noto Sans'} button{background:#33283a;border:none;border-radius:22px;box-shadow:none;text-shadow:none;min-height:44px;padding:0 20px} button.wybrana{background:#d8315b} button.wybrana label{color:white} button label{font-weight:600;font-size:16px}"""

    class Kamera(Gtk.Window):
        def __init__(self):
            super().__init__(title=t("Camera", "Kamera")); self.set_default_size(900, 600); self.zrodlo = self.pix = None; self.kat = 0; self.nowa, self.czeka = None, False
            c = Gtk.CssProvider(); c.load_from_data(w.kolory(CSS)); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), c, 800)
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16); self.add(b); g = Gtk.Box(spacing=8); b.pack_start(g, False, False, 0)
            self.druk = [(d["nazwa"], d["lokalny"], d["ip"]) for d in w.drukarki()] or [(t("Printer", "Drukarka"), w.PORT, "127.0.0.1")]; self.ktora, self.guziki = self.druk[0], []
            for d in self.druk:
                k = Gtk.Button(label=d[0]); k.set_can_focus(False); k.connect("clicked", lambda _k, d=d: self.wybierz(d)); self.guziki.append((d, k)); g.pack_start(k, False, False, 0)
            o = Gtk.Button(label=t("Rotate", "Obróć")); o.set_can_focus(False); o.connect("clicked", self.obroc); g.pack_end(o, False, False, 0)
            self.stos = Gtk.Overlay(); self.pole = Gtk.DrawingArea(); self.pole.connect("draw", self.rysuj); self.stos.add(self.pole); self.napis = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER); self.stos.add_overlay(self.napis); b.pack_start(self.stos, True, True, 0)
            self.connect("destroy", Gtk.main_quit); self.connect("notify::is-active", lambda *_: GLib.timeout_add(400, self.czy_widac)); self.show_all(); self.wybierz(self.ktora)

        def czy_widac(self):
            """Poza zakładką Kamera nie pobieramy obrazu, żeby nie zajmować sieci i procesora."""
            if self.is_active() and not self.zrodlo: self.polacz()
            elif not self.is_active() and self.zrodlo: self.zrodlo.koniec.set(); self.zrodlo = None
            return False

        def wybierz(self, d):
            self.ktora = d; self.kat = w.wczytaj_json(w.UST + "/kamera.json", {}).get(str(d[1]), 0)
            for x, k in self.guziki: (k.get_style_context().add_class if x is d else k.get_style_context().remove_class)("wybrana")
            self.pix = None; self.polacz()

        def polacz(self):
            if self.zrodlo: self.zrodlo.koniec.set()
            self.powiedz(t("Connecting…", "Łączę…")); z = Zrodlo(self.ktora, lambda j: self.odbierz(z, j), lambda s: GLib.idle_add(lambda: z is self.zrodlo and self.powiedz(s) and False)); self.zrodlo = z; z.start()

        def powiedz(self, s): self.pix = None; self.napis.set_text(s); self.pole.queue_draw()

        def odbierz(self, z, j):  # z wątku: trzymamy tylko najnowszy obraz, więc wolny komputer nie robi zaległości
            self.nowa = (z, j)
            if not self.czeka: self.czeka = True; GLib.timeout_add(100, self.pokaz)

        def pokaz(self):
            self.czeka = False; z, j = self.nowa
            if z is not self.zrodlo: return False
            try: l = GdkPixbuf.PixbufLoader.new_with_type("jpeg"); l.write(j); l.close(); self.pix = l.get_pixbuf().rotate_simple(self.kat)
            except GLib.Error: return False
            self.napis.set_text(""); self.pole.queue_draw(); return False

        def rysuj(self, pole, cr):
            if not self.pix: return
            a = pole.get_allocation(); pw, ph = self.pix.get_width(), self.pix.get_height(); s = min(a.width / pw, a.height / ph)
            cr.translate((a.width - pw * s) / 2, (a.height - ph * s) / 2); cr.scale(s, s); Gdk.cairo_set_source_pixbuf(cr, self.pix, 0, 0); cr.paint()

        def obroc(self, _b):
            self.kat = (self.kat + 90) % 360; u = w.wczytaj_json(w.UST + "/kamera.json", {}); u[str(self.ktora[1])] = self.kat; w.zapisz(w.UST + "/kamera.json", json.dumps(u))

    signal.signal(signal.SIGINT, signal.SIG_DFL); GLib.set_prgname("cranberry-kamera"); Kamera(); Gtk.main()


if __name__ == "__main__": main()

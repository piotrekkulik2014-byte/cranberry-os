"""Wspólny wygląd okien: menu z lewej, karty z prawej."""
import subprocess, threading
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa
import wspolne as w
t = w.t
CSS = b"""window,stack,viewport,scrolledwindow,.tlo{background:#17131a} label{color:#f3e9ee;font-size:16px} .tytul{font-size:28px;font-weight:700} .cien{color:#a18fa8;font-size:15px} .naglowek{font-weight:600;font-size:17px} image{color:#a18fa8}
.boczne{background:#0f0c11;padding:14px 0} .boczne button{background:none;border:none;border-radius:0;box-shadow:none;padding:13px 26px 13px 20px;min-height:28px} .boczne button:hover{background:#1c1620} .boczne button.wybrane{background:#221a27;box-shadow:inset 4px 0 #d8315b}
.karta{background:#221a27;border-radius:16px;padding:16px 20px} .b{background:#33283a;color:#f3e9ee;border:none;border-radius:22px;box-shadow:none;text-shadow:none;padding:8px 22px;min-height:30px;font-weight:600} .b label{font-weight:600} .b:hover{background:#40334a} .b:disabled{opacity:.45} .glowny{background:#d8315b} .glowny label{color:white} .glowny:hover{background:#e6446c}
.dobrze{color:#2fae97;font-size:15px} .uwaga{color:#e8932e;font-size:15px} entry{background:#2a2130;color:#f3e9ee;caret-color:#f3e9ee;border:none;border-radius:20px;min-height:40px;padding:0 18px;font-size:16px;box-shadow:none} entry:focus{box-shadow:inset 0 0 0 2px #d8315b}
switch{background:#40334a;border:none;border-radius:16px;min-height:30px;min-width:60px} switch:checked{background:#d8315b} switch slider{background:white;border:none;border-radius:14px;min-height:26px;min-width:26px;margin:2px} switch image{color:transparent}
scale{min-width:280px;min-height:44px} scale trough{background:#3d3046;min-height:10px;border:none;border-radius:5px} scale highlight{background:#d8315b;border:none;border-radius:5px} scale slider{background:white;min-width:28px;min-height:28px;margin:-10px;border:none;border-radius:14px;box-shadow:0 1px 3px rgba(0,0,0,.4)}
combobox button{background:#33283a;border:none;border-radius:22px;box-shadow:none;text-shadow:none;padding:4px 18px;min-height:38px} combobox button label,combobox arrow{color:#f3e9ee;font-size:15px} window.popup,window.popup menu,menu{background:#221a27} menuitem{padding:10px 14px} menuitem:hover{background:#40334a}
progressbar trough,progressbar progress{min-height:8px;border:none;border-radius:4px} progressbar trough{background:#3d3046} progressbar progress{background:#d8315b}
messagedialog,messagedialog box{background:#221a27} messagedialog button{background:#33283a;color:#f3e9ee;border:none;border-radius:8px;margin:6px;min-height:48px;box-shadow:none;text-shadow:none} spinner{color:#d8315b}
treeview.view{background:#17131a;color:#f3e9ee;font-size:15px;padding:7px} treeview.view:selected{background:#d8315b;color:white} treeview header button{background:#0f0c11;border:none;box-shadow:none;padding:10px} treeview header label{color:#a18fa8} textview,textview text{background:#0f0c11;color:#f3e9ee;font-family:monospace;font-size:14px}"""


def styl():
    c = Gtk.CssProvider(); c.load_from_data(w.kolory(CSS)); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), c, 700)
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", w.motyw() != "light")
def p(*a, lim=30, wejscie=None):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=lim, input=wejscie); return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e: return 1, str(e)
def czytaj(f, brak=""):
    try: return open(f, encoding="utf-8").read().strip()
    except OSError: return brak
def etykieta(x, klasa=None, zawijaj=True):
    e = Gtk.Label(label=x, xalign=0, wrap=zawijaj, wrap_mode=Pango.WrapMode.WORD_CHAR); klasa and e.get_style_context().add_class(klasa); return e
def guzik(napis, co, glowny=False):
    x = Gtk.Button(); x.add(Gtk.Label(label=napis)); x.get_style_context().add_class("b"); glowny and x.get_style_context().add_class("glowny"); x.connect("clicked", lambda *_: co(x)); return x


class Okno(Gtk.Window):
    """Strony: [(id, nazwa, ikona, funkcja)]"""
    def __init__(self, tytul, strony):
        super().__init__(title=tytul); self.set_default_size(1000, 600); self.maximize(); styl(); self.strony, self.guziki, self.zegar, self.strona = strony, {}, 0, ""
        rzad = Gtk.Box(); self.add(rzad); m = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); m.get_style_context().add_class("boczne"); rzad.pack_start(m, False, False, 0)
        prz = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, kinetic_scrolling=True); rzad.pack_start(prz, True, True, 0); self.tresc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=26); prz.add(self.tresc)
        for i, n, ik, _f in strony:
            b = Gtk.Button(); r = Gtk.Box(spacing=14); r.pack_start(Gtk.Image.new_from_icon_name(ik, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0); r.pack_start(etykieta(n, zawijaj=False), False, False, 0); b.add(r); b.connect("clicked", lambda _b, i=i: self.otworz(i)); m.pack_start(b, False, False, 0); self.guziki[i] = b
        self.connect("destroy", Gtk.main_quit); self.show_all(); self.otworz(strony[0][0])

    def otworz(self, i):
        if self.zegar: GLib.source_remove(self.zegar); self.zegar = 0
        self.strona = i; [(b.get_style_context().add_class if x == i else b.get_style_context().remove_class)("wybrane") for x, b in self.guziki.items()]
        _i, n, _ik, f = next(s for s in self.strony if s[0] == i); self.czysto(n); f(); self.tresc.show_all()

    def czysto(self, tytul):
        for x in self.tresc.get_children(): x.destroy()
        self.tresc.pack_start(etykieta(tytul, "tytul"), False, False, 0)

    def karta(self, tytul, opis="", klasa="cien", prawa=(), pod=None, ikona=None):
        k = Gtk.Box(spacing=16); k.get_style_context().add_class("karta"); l = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        if ikona: k.pack_start(Gtk.Image.new_from_icon_name(ikona, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
        l.pack_start(etykieta(tytul, "naglowek"), False, False, 0); k.opis = etykieta(opis, klasa); k.opis.set_no_show_all(not opis); l.pack_start(k.opis, False, False, 0)
        if pod: l.pack_start(pod, False, False, 6)
        k.pack_start(l, True, True, 0)
        for x in reversed(prawa): x.set_valign(Gtk.Align.CENTER); k.pack_end(x, False, False, 0)
        self.tresc.pack_start(k, False, False, 0); return k

    def przelacznik(self, stan, co):
        s = Gtk.Switch(active=stan); s.connect("notify::active", lambda x, _p: self.w_tle(lambda tak=x.get_active(): co(tak), lambda _r: None)); return s

    def w_tle(self, robota, potem):
        """Długie rzeczy robi obok, więc okno nigdy się nie zawiesza."""
        strona = self.strona
        def bieg():
            try: r = robota()
            except Exception as e: r = e
            GLib.idle_add(lambda: (potem(r) if strona == self.strona else None) and False)
        threading.Thread(target=bieg, daemon=True).start()

    def pytanie(self, x, tak, anuluj=True):
        d = Gtk.MessageDialog(transient_for=self, modal=True, text=x); anuluj and d.add_button(t("Cancel", "Anuluj"), 0); d.add_button(tak, 1); r = d.run(); d.destroy(); return r == 1
    def info(self, x): self.pytanie(x, "OK", False)
    def wpisz(self, x, podpis, ukryj=False, tekst=""):
        d = Gtk.MessageDialog(transient_for=self, modal=True, text=x); d.add_button(t("Cancel", "Anuluj"), 0); d.add_button("OK", 1); d.set_default_response(1)
        e = Gtk.Entry(text=tekst, placeholder_text=podpis, visibility=not ukryj, activates_default=True, margin=14); d.get_message_area().pack_start(e, False, False, 0); d.show_all(); r = d.run(); x = e.get_text(); d.destroy(); return x if r == 1 else None
    def co_chwile(self, f, ms=2000): self.zegar = GLib.timeout_add(ms, lambda: (f(), True)[1])

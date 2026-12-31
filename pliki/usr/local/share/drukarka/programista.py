#!/usr/bin/python3
"""Narzędzia programisty (dodatek): terminal, dzienniki i usługi."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wyglad import *  # noqa
gi.require_version("Vte", "2.91")
from gi.repository import Vte  # noqa
L = w.DOM + "/printer_data/logs/"
DZIENNIKI = [("Klipper", ["tail", "-n", "400", L + "klippy.log"]), ("Moonraker", ["tail", "-n", "400", L + "moonraker.log"]), ("KlipperScreen", ["tail", "-n", "400", L + "KlipperScreen.log"]), ("System", ["sudo", "-n", "journalctl", "-b", "-n", "400", "--no-pager", "-o", "short-iso"]), (t("Errors", "Błędy"), ["sudo", "-n", "journalctl", "-b", "-p", "warning", "-n", "400", "--no-pager"])]
USLUGI = ["klipper", "moonraker", "nginx", "ssh", "siec-drukarek", "ekran", "kamera"]


class Programista(Okno):
    def __init__(self):
        self.vte = None
        super().__init__(t("Developer", "Programista"), [("terminal", "Terminal", "utilities-terminal-symbolic", self.terminal), ("dzienniki", t("Logs", "Dzienniki"), "text-x-generic-symbolic", self.dzienniki), ("uslugi", t("Services", "Usługi"), "system-run-symbolic", self.uslugi)])

    def terminal(self):
        if not self.vte:
            self.vte = v = Vte.Terminal(); v.set_scrollback_lines(5000); k = Gdk.RGBA(); m = w.kolory("#0f0c11 #f3e9ee").split(); tlo, txt = Gdk.RGBA(), Gdk.RGBA(); tlo.parse(m[0]); txt.parse(m[1]); v.set_colors(txt, tlo, None); v.set_size_request(-1, max(300, self.get_screen().get_height() - 200))
            def start(*_): v.spawn_async(Vte.PtyFlags.DEFAULT, w.DOM, ["/bin/bash", "-l"], None, 0, None, None, -1, None, None)
            v.connect("child-exited", start); v.connect("key-press-event", self.klawisze); start()
        self.tresc.pack_start(self.vte, True, True, 0); GLib.idle_add(lambda: self.vte.grab_focus() and False)

    def klawisze(self, v, e):
        if e.state & Gdk.ModifierType.CONTROL_MASK and e.state & Gdk.ModifierType.SHIFT_MASK:
            if e.keyval in (Gdk.KEY_C, Gdk.KEY_c): v.copy_clipboard_format(Vte.Format.TEXT); return True
            if e.keyval in (Gdk.KEY_V, Gdk.KEY_v): v.paste_clipboard(); return True
        return False

    def czysto(self, tytul):
        if self.vte and self.vte.get_parent(): self.tresc.remove(self.vte)  # terminal działa dalej, gdy oglądasz dzienniki
        super().czysto(tytul)

    def dzienniki(self):
        r = Gtk.Box(spacing=8); self.tresc.pack_start(r, False, False, 0); v = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR); self.tresc.pack_start(v, True, True, 0)
        def pokaz(c): self.w_tle(lambda: p(*c), lambda x: v.get_buffer().set_text("\n".join(reversed(x[1].splitlines())) if isinstance(x, tuple) else str(x)))
        for n, c in DZIENNIKI: r.pack_start(guzik(n, lambda _b, c=c: pokaz(c)), False, False, 0)
        pokaz(DZIENNIKI[0][1])

    def uslugi(self):
        def restart(b, u): b.set_sensitive(False); self.w_tle(lambda: p("sudo", "-n", "systemctl", "restart", u, lim=60), lambda _r: self.otworz("uslugi"))
        for u in USLUGI:
            s = p("systemctl", "is-active", u)[1]; self.karta(u, {"active": t("Running", "Działa"), "inactive": t("Stopped", "Zatrzymana"), "failed": t("Failed", "Błąd")}.get(s, s), "dobrze" if s == "active" else "cien" if s == "inactive" else "uwaga", prawa=[guzik(t("Restart", "Uruchom ponownie"), lambda b, u=u: (u not in ("klipper", "moonraker") or self.pytanie(t("This will stop a print in progress. Continue?", "Przerwie to trwający wydruk. Kontynuować?"), t("Restart", "Uruchom ponownie"))) and restart(b, u))])


if __name__ == "__main__": GLib.set_prgname("cranberry-programista"); Programista(); Gtk.main()

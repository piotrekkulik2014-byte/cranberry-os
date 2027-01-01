#!/usr/bin/python3
"""Menedżer procesów (dodatek)."""
import glob, os, re, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wyglad import *  # noqa
WAZNE = ("klippy.py", "moonraker", "Xorg", "pasek.py", "openbox", "systemd", "sesja-drukarki", "xinit", "klipper-mcu", "siec.py")
ZNANE = {"klippy.py": "Klipper", "moonraker": "Moonraker", "screen.py": "KlipperScreen", "ekran_klippera.py": "KlipperScreen", "kamera.py": t("Camera", "Kamera"), "przegladarka.py": t("Browser", "Przeglądarka"), "ustawienia.py": t("Settings", "Ustawienia"), "pasek.py": t("Top bar", "Górny pasek"), "siec.py": t("Printer connections", "Połączenia z drukarkami"), "Xorg": t("Display", "Ekran"), "orca-slicer": "OrcaSlicer", "programista.py": t("Developer", "Programista"), "procesy.py": t("Processes", "Procesy")}


STRONA = os.sysconf("SC_PAGE_SIZE")


def proces(c):
    """Prawdziwa nazwa procesu. Dla programów w Pythonie i skryptów to nazwa pliku, a nie „python3”."""
    n = os.path.basename(c[0].split()[0]) if c[0] else ""
    if re.fullmatch(r"python[\d.]*|bash|sh", n):
        if "-m" in c[:-1]: return c[c.index("-m") + 1]
        return next((os.path.basename(x) for x in c[1:] if x and not x.startswith("-")), n)
    return n.rstrip(":")


class Procesy(Gtk.Window):
    def __init__(self):
        super().__init__(title=t("Processes", "Procesy")); self.set_default_size(1000, 600); self.maximize(); styl(); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20); self.add(b)
        g = Gtk.Box(spacing=26); b.pack_start(g, False, False, 0); self.cpu, self.ram = etykieta("", "naglowek"), etykieta("", "naglowek"); g.pack_start(self.cpu, False, False, 0); g.pack_start(self.ram, False, False, 0)
        self.koniec = guzik(t("End process", "Zakończ proces"), self.zakoncz); self.koniec.set_sensitive(False); g.pack_end(self.koniec, False, False, 0)
        # stała wysokość wierszy i gotowe napisy: GTK rysuje tylko to, co widać i co naprawdę się zmieniło
        self.m = Gtk.ListStore(int, str, int, int, str, str, str, str); v = Gtk.TreeView(model=self.m); self.w = v.get_selection(); self.w.connect("changed", lambda s: self.koniec.set_sensitive(bool(s.get_selected()[1])))
        for tekst, i, n, szer in ((5, 5, t("Application", "Aplikacja"), 250), (1, 1, t("Process", "Proces"), 250), (0, 0, "PID", 90), (6, 2, "CPU", 90), (7, 3, t("Memory", "Pamięć"), 130), (4, 4, t("User", "Użytkownik"), 130)):
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END if i in (1, 5) else Pango.EllipsizeMode.NONE); k = Gtk.TreeViewColumn(n, r, text=tekst); k.set_sort_column_id(i); k.set_sizing(Gtk.TreeViewColumnSizing.FIXED); k.set_fixed_width(szer); k.set_expand(i in (1, 5)); v.append_column(k)
        v.set_fixed_height_mode(True); v.set_enable_search(False); self.m.set_sort_column_id(3, Gtk.SortType.DESCENDING); self.przewijanie = s = Gtk.ScrolledWindow(); s.add(v); b.pack_start(s, True, True, 0); self.stare, self.kiedy, self.wiersze, self.pewne = {}, 0, {}, {}
        self.m.connect("sort-column-changed", lambda _m: GLib.idle_add(self.na_gore)); self.connect("focus-in-event", lambda *_: self.odswiez() and False)
        self.connect("destroy", Gtk.main_quit); self.show_all(); self.odswiez(); self.na_gore(); GLib.timeout_add(2000, lambda: not self.is_active() or self.odswiez())

    def na_gore(self): self.przewijanie.get_vadjustment().set_value(0); return False

    def opis(self, x, rodzic):
        """To, co w procesie się nie zmienia. Czytane raz."""
        c = open(f"/proc/{x}/cmdline").read().split("\0"); n = proces(c) or open(f"/proc/{x}/comm").read().strip()
        return rodzic, n, next((v for k, v in ZNANE.items() if any(k in os.path.basename(z) for z in c[:3])), ""), {0: "system", 1000: "drukarka"}.get(os.stat(f"/proc/{x}").st_uid, "system")

    def odswiez(self):
        teraz = time.monotonic(); dt = max(.1, teraz - self.kiedy); hz = os.sysconf("SC_CLK_TCK"); nowe, pewne, stan, suma = {}, {}, {}, 0
        for x in os.listdir("/proc"):
            if not x.isdigit(): continue
            try:
                a = open(f"/proc/{x}/stat").read().rpartition(")")[2].split()
                if a[20] == "0" or a[21] == "0": continue  # wątki jądra nie mają własnej pamięci
                z = open(f"/proc/{x}/statm").read().split(); klucz = (int(x), a[19]); o = self.pewne.get(klucz)
                if not o or o[1] in ("bash", "sh", "python3") or o[0] != int(a[1]) or klucz not in self.stare: o = self.opis(x, int(a[1]))  # tuż po starcie proces potrafi jeszcze zmienić program
            except (OSError, IndexError, ValueError): continue
            pewne[klucz] = o; nowe[klucz] = cz = int(a[11]) + int(a[12]); u = max(0, cz - self.stare.get(klucz, cz)) * 100 / hz / dt; suma += u
            stan[klucz[0]] = (klucz, o, round(u), round((int(z[1]) - int(z[2])) * STRONA / 1048576))  # bez bibliotek, z których kilka programów korzysta naraz
        for klucz in list(self.wiersze):
            if klucz not in nowe: self.m.remove(self.wiersze.pop(klucz)[0])
        for pid, (klucz, o, u, mb) in stan.items():
            apl, q = "", pid
            while q in stan and not apl: apl, q = stan[q][1][2], stan[q][1][0]  # proces pomocniczy należy do aplikacji, która go uruchomiła
            d = (o[1], u, mb, apl or "Linux"); w = self.wiersze.get(klucz)
            if not w: self.wiersze[klucz] = [self.m.append([pid, d[0], u, mb, o[3], d[3], f"{u}%", f"{mb} MB"]), d]
            elif w[1] != d:
                zm = {k: x for k, x, y in zip((1, 2, 3, 5), d, w[1]) if x != y}
                if 2 in zm: zm[6] = f"{u}%"
                if 3 in zm: zm[7] = f"{mb} MB"
                self.m.set(w[0], list(zm), list(zm.values())); w[1] = d
        self.stare, self.pewne, self.kiedy = nowe, pewne, teraz; i = {l.split(":")[0]: int(l.split()[1]) // 1024 for l in open("/proc/meminfo")}
        g = sum(int(czytaj(f, "0")) for f in glob.glob("/sys/class/drm/card*/device/mem_info_gtt_used")) >> 20  # pamięć zajęta przez obraz, której nie widać przy żadnym procesie
        self.cpu.set_text(f"CPU: {min(100, suma / os.cpu_count()):.0f}%"); self.ram.set_text(f"{t('Memory', 'Pamięć')}: {i['MemTotal'] - i['MemAvailable']} / {i['MemTotal']} MB" + (t(f"  (graphics {g} MB)", f"  (grafika {g} MB)") if g else "")); return True

    def zakoncz(self, _b):
        m, it = self.w.get_selected()
        if not it: return
        pid, n = m[it][0], m[it][1]; wazny = any(x in czytaj(f"/proc/{pid}/cmdline") for x in WAZNE) or pid < 300
        tekst = t(f"End “{n}”?", f"Zakończyć „{n}”?") + ("\n\n" + t("This is a system process. Ending it may stop the current print or the display.", "To proces systemowy. Jego zakończenie może przerwać wydruk albo wyłączyć ekran.") if wazny else "")
        if Okno.pytanie(self, tekst, t("End process", "Zakończ")):
            try: os.kill(pid, signal.SIGTERM)
            except PermissionError: subprocess.run(["sudo", "-n", "kill", str(pid)])
            except ProcessLookupError: pass


if __name__ == "__main__": GLib.set_prgname("cranberry-procesy"); Procesy(); Gtk.main()

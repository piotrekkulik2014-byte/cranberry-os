#!/usr/bin/python3
"""Menedżer procesów (dodatek)."""
import os, re, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wyglad import *  # noqa
WAZNE = ("klippy.py", "moonraker", "Xorg", "pasek.py", "openbox", "systemd", "sesja-drukarki", "xinit", "klipper-mcu", "siec.py")
ZNANE = {"klippy.py": "Klipper", "moonraker": "Moonraker", "screen.py": "KlipperScreen", "ekran_klippera.py": "KlipperScreen", "przegladarka.py": t("Browser", "Przeglądarka"), "ustawienia.py": t("Settings", "Ustawienia"), "pasek.py": t("Top bar", "Górny pasek"), "siec.py": t("Printer connections", "Połączenia z drukarkami"), "Xorg": t("Display", "Ekran"), "orca-slicer": "OrcaSlicer", "programista.py": t("Developer", "Programista"), "procesy.py": t("Processes", "Procesy")}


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
        self.m = Gtk.ListStore(int, str, float, float, str, str); v = Gtk.TreeView(model=self.m); self.w = v.get_selection(); self.w.connect("changed", lambda s: self.koniec.set_sensitive(bool(s.get_selected()[1])))
        for i, (n, f) in ((5, (t("Application", "Aplikacja"), None)), (1, (t("Process", "Proces"), None)), (0, ("PID", None)), (2, ("CPU", "%.0f%%")), (3, (t("Memory", "Pamięć"), "%.0f MB")), (4, (t("User", "Użytkownik"), None))):
            r = Gtk.CellRendererText(); k = Gtk.TreeViewColumn(n, r, text=i); k.set_sort_column_id(i); k.set_expand(i in (1, 5))
            if f: k.set_cell_data_func(r, lambda _k, r, m, it, d: r.set_property("text", d[1] % m[it][d[0]]), (i, f))
            v.append_column(k)
        self.m.set_sort_column_id(3, Gtk.SortType.DESCENDING); s = Gtk.ScrolledWindow(); s.add(v); b.pack_start(s, True, True, 0); self.stare, self.kiedy, self.wiersze = {}, 0, {}
        self.connect("destroy", Gtk.main_quit); self.show_all(); self.odswiez(); GLib.timeout_add(2000, self.odswiez)

    def odswiez(self):
        teraz, dt, nowe, jest = time.monotonic(), max(.1, time.monotonic() - self.kiedy), {}, set(); hz = os.sysconf("SC_CLK_TCK"); suma = 0; wszystkie = {}
        for x in os.listdir("/proc"):
            if not x.isdigit(): continue
            try:
                a = open(f"/proc/{x}/stat").read().rpartition(")")[2].split(); c = open(f"/proc/{x}/cmdline").read().split("\0"); uid = os.stat(f"/proc/{x}").st_uid
                razem, wspolna = (int(z) for z in open(f"/proc/{x}/statm").read().split()[1:3])  # bez bibliotek, z których kilka programów korzysta naraz
                if not razem: continue
                n = proces(c) or open(f"/proc/{x}/comm").read().strip()
            except (OSError, IndexError, ValueError): continue
            wszystkie[int(x)] = (int(a[1]), n, next((v for k, v in ZNANE.items() if any(k in os.path.basename(z) for z in c[:3])), ""), int(a[11]) + int(a[12]), (razem - wspolna) * STRONA / 1048576, uid)
        for pid, (rodzic, n, _z, cz, mb, uid) in wszystkie.items():
            nowe[pid] = cz; u = max(0, cz - self.stare.get(pid, cz)) * 100 / hz / dt; suma += u; jest.add(pid); apl, p = "", pid
            while p in wszystkie and not apl: apl, p = wszystkie[p][2], wszystkie[p][0]  # proces pomocniczy należy do aplikacji, która go uruchomiła
            d = [pid, n, u, mb, {0: "system", 1000: "drukarka"}.get(uid, "system"), apl or "Linux"]
            if pid in self.wiersze: self.m.set(self.wiersze[pid], [1, 2, 3, 5], [d[1], d[2], d[3], d[5]])
            else: self.wiersze[pid] = self.m.append(d)
        for pid in list(self.wiersze):
            if pid not in jest: self.m.remove(self.wiersze.pop(pid))
        self.stare, self.kiedy = nowe, teraz; i = {l.split(":")[0]: int(l.split()[1]) // 1024 for l in open("/proc/meminfo")}
        self.cpu.set_text(f"CPU: {min(100, suma / os.cpu_count()):.0f}%"); self.ram.set_text(f"{t('Memory', 'Pamięć')}: {i['MemTotal'] - i['MemAvailable']} / {i['MemTotal']} MB"); return True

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

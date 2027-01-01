"""Co robią drukarki: postęp na pasku i wiadomość, gdy druk się skończy albo stanie. Tylko czyta, niczym nie steruje."""
import json, threading, time, urllib.request
import wspolne as w
t = w.t
PYTANIE = "/printer/objects/query?print_stats&virtual_sdcard"
TRWA = ("printing", "paused")


def pobierz(port, sciezka=PYTANIE):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{sciezka}", timeout=4) as r: return json.loads(r.read(200_000))["result"]


def lista():
    """Drukarki z sieci i ta podłączona kablem, jeśli jest."""
    d = [(x["nazwa"], x["lokalny"]) for x in w.drukarki()]; return d + ([] if w.bez_drukarki() else [(t("Printer", "Drukarka"), w.PORT)])


def stan(wynik):
    """(stan, postęp 0-1, ile sekund zostało albo None, plik) z odpowiedzi Moonrakera."""
    s = wynik.get("status") or {}; d, k = s.get("print_stats") or {}, s.get("virtual_sdcard") or {}
    p = min(1.0, max(0.0, float(k.get("progress") or 0))); trwa = float(d.get("print_duration") or 0)
    return str(d.get("state") or ""), p, trwa / p - trwa if p >= .03 and trwa > 60 else None, str(d.get("filename") or "").rsplit("/", 1)[-1].removesuffix(".gcode")


def czas(s):
    m = max(1, round(s / 60)); return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def napis(stany):
    """Krótki tekst na pasek. Przy kilku drukach pokazuje ten, który skończy się najwcześniej."""
    d = sorted((s for s in stany.values() if s[0] in TRWA), key=lambda s: (s[0] != "paused", s[2] is None, s[2] or 0))
    if not d: return ""
    s = d[0]; n = f"{int(s[1] * 100)}%"
    n += t(" · paused", " · pauza") if s[0] == "paused" else f" · {czas(s[2])}" if s[2] else ""
    return n + (f"  (+{len(d) - 1})" if len(d) > 1 else "")


def zmiana(nazwa, stary, nowy):
    """Wiadomość po zmianie stanu: (tytuł, opis, czy ma czekać na dotknięcie) albo None."""
    if not stary or stary[0] not in TRWA or stary[0] == nowy[0]: return None
    plik = nowy[3] or stary[3]; opis = f"{nazwa} · {plik}" if plik else nazwa
    if nowy[0] == "complete": return t("Print finished", "Druk skończony"), opis, True
    if nowy[0] == "error": return t("Print stopped by an error", "Druk przerwany przez błąd"), opis, True
    if nowy[0] == "paused": return t("Print paused", "Druk wstrzymany"), opis, True
    return None


class Pilnuj(threading.Thread):
    """Co kilka sekund pyta drukarki. na_pasek(tekst) i na_wiadomosc(tytuł, opis, czeka) są wołane z tego wątku."""
    def __init__(self, na_pasek, na_wiadomosc, co_ile=4): super().__init__(daemon=True); self.na_pasek, self.na_wiadomosc, self.co_ile, self.stany, self.bledy = na_pasek, na_wiadomosc, co_ile, {}, {}

    def sprawdz(self):
        teraz = lista()
        for nazwa, port in teraz:
            try: n = stan(pobierz(port)); self.bledy[port] = 0
            except Exception:  # drukarka wyłączona albo chwilowy brak sieci: stary stan trzymamy przez chwilę, żeby pasek nie migał
                self.bledy[port] = self.bledy.get(port, 0) + 1
                if self.bledy[port] >= 5: self.stany.pop(port, None)
                continue
            z = zmiana(nazwa, self.stany.get(port), n); self.stany[port] = n
            if z: self.na_wiadomosc(*z)
        for p in set(self.stany) - {p for _n, p in teraz}: del self.stany[p]
        self.na_pasek(napis(self.stany))

    def run(self):
        while True:
            try: self.sprawdz()
            except Exception as e: print("druk:", type(e).__name__, e, flush=True)
            time.sleep(self.co_ile)

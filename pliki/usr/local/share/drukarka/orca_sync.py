# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.orcaslicer.plugin]
# name = "Orca Sync"
# description = "Backs up all your filament, process and printer profiles as soon as you turn it on, and keeps them identical on every computer. Uses your own cloud folder (iCloud, Google Drive, Dropbox, OneDrive) or a printer with Moonraker. No Orca Cloud account needed."
# author = "Piotrek 644381"
# version = "1.2.0"
# ///
"""Orca Sync: wszystkie Twoje profile takie same na każdym komputerze.

Jak to działa: każdy komputer zapisuje w magazynie JEDEN własny plik ze wszystkimi profilami i nigdy nie rusza plików innych
komputerów. Dzięki temu dwa komputery nie nadpiszą sobie nawzajem danych, a każdy z tych plików jest zarazem pełną kopią.
Przy synchronizacji dla każdego profilu wygrywa nowsza wersja, a poprzednia zostaje w kopiach na tym komputerze.
"""
import base64, hashlib, io, json, os, re, sys, threading, time, traceback, urllib.error, urllib.parse, urllib.request, uuid, zipfile
"".encode("cp437")  # nazwy w ZIP-ach; wczytane teraz, żeby Orca nie pytała o to później
try: import orca
except ImportError: orca = None  # testy bez OrcaSlicera

WERSJA, FORMAT, FOLDER, LIMIT = "1.1.0", 1, "Orca Sync", 8_000_000
TAJNE = re.compile(r"(apikey|api_key|password|passwd|access_code|token|printhost_user|printhost_cafile)$", re.I)  # nigdy nie opuszczają komputera
ADRES = ("print_host", "print_host_webui")  # adres drukarki bywa inny na każdym komputerze
ROZSZERZENIA = {".json", ".stl", ".svg", ".png", ".jpg", ".jpeg", ".3mf", ".step", ".stp", ".obj", ".txt", ".ini"}


# ---------------------------------------------------------------- pliki
def skrot(b): return hashlib.sha256(b).hexdigest()

def bezpieczna(s):
    """Czy ścieżka z obcego pliku na pewno zostanie w folderze profili."""
    if not isinstance(s, str) or not s or len(s) > 400 or "\\" in s or "\0" in s or s.startswith("/") or re.match(r"[A-Za-z]:", s): return False
    c = s.split("/"); return all(x not in ("", ".", "..") and not x.endswith((" ", ".")) and not re.search(r'[<>:"|?*\x00-\x1f]', x) for x in c) and os.path.splitext(s)[1].lower() in ROZSZERZENIA

def profil(b):
    try: d = json.loads(b); return d if isinstance(d, dict) else None
    except ValueError: return None

def lokalny(h): return str(h or "").split("//")[-1].startswith(("127.", "localhost", "[::1]"))

def do_wyslania(b):
    """(treść bez haseł, odcisk). Odcisk pomija hasła i adres drukarki, bo te są osobne na każdym komputerze."""
    d = profil(b)
    if d is None: return b, skrot(b)
    d = {k: v for k, v in d.items() if not TAJNE.search(k) and not (k in ADRES and lokalny(v))}
    odcisk = skrot(json.dumps({k: v for k, v in d.items() if k not in ADRES}, sort_keys=True, ensure_ascii=False).encode())
    return json.dumps(d, ensure_ascii=False, indent=4).encode(), odcisk

def do_zapisu(nowe, stare):
    """Wstawia do profilu z innego komputera hasła i adres, które były tutaj."""
    n, s = profil(nowe), profil(stare) if stare is not None else None
    if n is None or s is None: return nowe
    for k, v in s.items():
        if TAJNE.search(k) or k in ADRES and v: n[k] = v
    return json.dumps(n, ensure_ascii=False, indent=4).encode()

def pisz(plik, b):
    os.makedirs(os.path.dirname(plik), exist_ok=True); t = plik + ".nowy"
    with open(t, "wb") as f: f.write(b); f.flush(); os.fsync(f.fileno())
    os.replace(t, plik)

def oznacz_info(plik):
    """Profil zmieniony przez nas ma też trafić do Orca Cloud, inaczej chmura przywróciłaby starą wersję."""
    i = os.path.splitext(plik)[0] + ".info"
    try: s = open(i, encoding="utf-8").read()
    except OSError: return
    if re.search(r"(?m)^setting_id *= *\S", s): pisz(i, re.sub(r"(?m)^sync_info *=.*$", "sync_info = update", s).encode())


# ---------------------------------------------------------------- magazyny
class Blad(Exception): pass

class MagazynFolder:
    """Folder w iCloud, Dysku Google, Dropboxie albo OneDrive. Internetem zajmuje się ten program, a nie wtyczka."""
    def __init__(self, folder): self.folder = os.path.join(os.path.expanduser(folder), FOLDER)
    def lista(self):
        if not os.path.isdir(os.path.dirname(self.folder)): raise Blad("folder")
        if not os.path.isdir(self.folder): return []
        return [n for n in os.listdir(self.folder) if re.fullmatch(r"komputer-[0-9a-f]{8}\.json", n)]
    def czytaj(self, n):
        with open(os.path.join(self.folder, n), "rb") as f: return f.read()
    def zapisz(self, n, b):
        if not os.path.isdir(self.folder): os.mkdir(self.folder)
        with open(os.path.join(self.folder, n), "wb") as f: f.write(b)  # suma w środku wykryje niedokończony zapis

class MagazynMoonraker:
    """Komputer z Cranberry OS albo drukarka z Klipperem w domowej sieci."""
    def __init__(self, adres):
        a = re.sub(r"^https?://", "", adres.strip()).strip("/"); self.u = "http://" + (a if ":" in a else a + ":7125")
        if not re.fullmatch(r"http://[A-Za-z0-9.-]{1,80}:\d{2,5}", self.u): raise Blad("adres")
    def _p(self, u, dane=None, naglowki={}):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(self.u + u, data=dane, headers=naglowki), timeout=20) as r: return r.read(200_000_000)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            raise Blad("odmowa" if e.code in (401, 403) else "siec")
        except PermissionError: raise
        except urllib.error.URLError as e:
            if isinstance(e.reason, PermissionError): raise e.reason
            raise Blad("siec")
        except (OSError, ValueError): raise Blad("siec")
    def lista(self):
        r = json.loads(self._p("/server/files/list?root=config") or b"{}").get("result", [])
        return [os.path.basename(x["path"]) for x in r if re.fullmatch(r"orca-sync/komputer-[0-9a-f]{8}\.json", x.get("path", ""))]
    def czytaj(self, n): return self._p("/server/files/config/orca-sync/" + n) or b""
    def zapisz(self, n, b):
        g = uuid.uuid4().hex; pola = "".join(f'--{g}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in (("root", "config"), ("path", "orca-sync")))
        c = (pola + f'--{g}\r\nContent-Disposition: form-data; name="file"; filename="{n}"\r\nContent-Type: application/json\r\n\r\n').encode() + b + f"\r\n--{g}--\r\n".encode()
        if self._p("/server/files/upload", c, {"Content-Type": "multipart/form-data; boundary=" + g}) is None: raise Blad("siec")


# ---------------------------------------------------------------- synchronizacja
class Sync:
    def __init__(self, dane, profile, nazwa=None):
        self.dane, self.profile, self.blokada = dane, profile, threading.Lock(); os.makedirs(dane, exist_ok=True)
        self.ust = self._json("ustawienia.json", {}); self.stan = self._json("stan.json", {"pliki": {}})
        if self.stan.get("folder") != os.path.basename(profile): self.stan = {"pliki": {}}  # inne konto w Orce: zaczynamy od nowa, niczego nie uznając za usunięte
        if not re.fullmatch(r"[0-9a-f]{8}", str(self.ust.get("id"))): self.ust.update(id=uuid.uuid4().hex[:8], nazwa=nazwa or os.environ.get("COMPUTERNAME") or {"darwin": "Mac", "win32": "Windows"}.get(sys.platform, "Linux")); self.zapisz_ust()

    def _json(self, n, brak):
        try: d = json.load(open(os.path.join(self.dane, n), encoding="utf-8")); return d if isinstance(d, dict) else brak
        except (OSError, ValueError): return brak
    def zapisz_ust(self): pisz(os.path.join(self.dane, "ustawienia.json"), json.dumps(self.ust, ensure_ascii=False, indent=1).encode())

    def magazyn(self):
        if self.ust.get("rodzaj") == "folder" and self.ust.get("folder"): return MagazynFolder(self.ust["folder"])
        if self.ust.get("rodzaj") == "moonraker" and self.ust.get("adres"): return MagazynMoonraker(self.ust["adres"])
        raise Blad("brak")

    def skanuj(self):
        """{ścieżka: (odcisk, treść, czas zmiany)} oraz lista plików, których nie da się przenieść."""
        w, pominiete = {}, []
        for kat, _d, pliki in os.walk(self.profile):
            for n in pliki:
                p = os.path.join(kat, n); s = os.path.relpath(p, self.profile).replace(os.sep, "/")
                if n.startswith(".") or os.path.splitext(n)[1].lower() not in ROZSZERZENIA: continue
                try:
                    if os.path.getsize(p) > LIMIT or not bezpieczna(s): raise ValueError
                    with open(p, "rb") as f: b = f.read()
                    if n.lower().endswith(".json") and profil(b) is None: raise ValueError  # Orca właśnie go zapisuje albo jest uszkodzony
                    t, o = do_wyslania(b); w[s] = (o, t, int(os.path.getmtime(p) * 1000))
                except (OSError, ValueError, PermissionError): pominiete.append(s)
        return w, pominiete

    @staticmethod
    def pakuj(ident, nazwa, pliki, wybrane, rola=""):
        t = json.dumps(dict(format=FORMAT, id=ident, nazwa=nazwa, rola=rola, kiedy=int(time.time()), wybrane=wybrane, pliki=pliki), ensure_ascii=False, sort_keys=True)
        return json.dumps(dict(suma=skrot(t.encode()), dane=t), ensure_ascii=False).encode()

    @staticmethod
    def rozpakuj(b):
        """Niedokończony, uszkodzony albo obcy plik jest pomijany w całości."""
        try:
            z = json.loads(b); t = z["dane"]
            if skrot(t.encode()) != z["suma"]: return None
            d = json.loads(t)
            if d["format"] > FORMAT: raise Blad("wersja")
            czyste = {}
            for s, e in d["pliki"].items():
                if not bezpieczna(s) or not isinstance(e.get("czas"), int): continue
                if e.get("usuniety"): czyste[s] = dict(czas=e["czas"], usuniety=True); continue
                tresc = e["tekst"].encode() if "tekst" in e else base64.b64decode(e["b64"])
                if len(tresc) <= LIMIT and do_wyslania(tresc)[1] == e["odcisk"]: czyste[s] = e
            d["pliki"] = czyste; return d
        except (ValueError, KeyError, TypeError, AttributeError): return None

    # Cranberry OS domyślnie tylko odbiera: jego zmiany nie mogą przez przypadek trafić na komputer, z którego są profile.
    # W drugą stronę działa ZIP albo dwie osobne zgody: wysyłanie na Cranberry OS i przyjmowanie na tamtym komputerze.
    def wysyla(self): return self.ust.get("rola") != "cranberry" or self.ust.get("wysylanie") is True
    def przyjmuje(self, d): return d.get("rola") != "cranberry" or self.ust.get("od_cranberry") is True

    def synchronizuj(self, zgoda_na_usuwanie=False, wybrane=None):
        with self.blokada: return self._synchronizuj(zgoda_na_usuwanie, wybrane or {})

    def _synchronizuj(self, zgoda, wybrane):
        m = self.magazyn(); moj = f"komputer-{self.ust['id']}.json"; teraz = int(time.time() * 1000); pierwszy = not self.stan["pliki"] and not self.stan.get("kiedy")
        if not os.path.isdir(self.profile): raise Blad("profile")
        tu, pominiete = self.skanuj(); baza = self.stan["pliki"]; komputery, inne, uszkodzone = [], {}, 0
        for n in sorted(m.lista()):
            if n == moj: continue
            d = self.rozpakuj(m.czytaj(n))
            if d is None: uszkodzone += 1; continue
            komputery.append(dict(id=d["id"], nazwa=str(d["nazwa"])[:40], kiedy=d["kiedy"], ile=sum(not e.get("usuniety") for e in d["pliki"].values()), wybrane=d.get("wybrane") or {}, rola=d.get("rola") or "", wstrzymany=not self.przyjmuje(d)))
            if not self.przyjmuje(d): komputery[-1]["wybrane"] = {}; continue
            for s, e in d["pliki"].items():
                if s not in inne or self.waga(e) > self.waga(inne[s]): inne[s] = e

        # co mam ja: czas zmienia się tylko wtedy, gdy naprawdę zmieniła się treść
        moje = {}
        for s, (o, t, czas) in tu.items():
            b = baza.get(s)
            if b and b.get("odcisk") == o: cz = b["czas"]
            else: cz = max(min(czas, teraz), b["czas"] + 1 if b else 0)
            moje[s] = dict(czas=cz, odcisk=o, **self.tresc(t))
        znikniete = [s for s, b in baza.items() if s not in tu and s not in pominiete and not b.get("usuniety")]
        for s, b in baza.items():
            if s not in tu and s not in pominiete: moje[s] = dict(czas=b["czas"] if b.get("usuniety") else max(teraz, b["czas"] + 1), usuniety=True)
        zywe = sum(not b.get("usuniety") for b in baza.values())
        if not zgoda and len(znikniete) > max(5, zywe * .3): return dict(stan="pytanie", kto="tu", ile=len(znikniete), komputery=komputery)

        zapisz, usun, konflikty = {}, [], []
        for s, e in inne.items():
            a = moje.get(s)
            if s in pominiete: continue
            if a and not a.get("usuniety") and not e.get("usuniety") and a["odcisk"] == e["odcisk"]: a["czas"] = max(a["czas"], e["czas"]); continue
            if a and self.waga(a) >= self.waga(e): continue
            if e.get("usuniety"):
                if not a or a.get("usuniety"): moje[s] = e; continue
                if pierwszy: a["czas"] = e["czas"] + 1; continue  # nowy komputer niczego nie traci
                usun.append(s); continue
            if a and not a.get("usuniety") and a["odcisk"] != (baza.get(s) or {}).get("odcisk"): konflikty.append(s)
            zapisz[s] = e
        if not zgoda and len(usun) > max(5, len(tu) * .3): return dict(stan="pytanie", kto="inny", ile=len(usun), komputery=komputery)

        zmiany = [s for s in zapisz if s in tu] + usun; nowe = [s for s in zapisz if s not in tu]
        if zmiany or nowe: self.kopia()  # stan sprzed zmiany; bez udanej kopii nic nie nadpisujemy
        for s, e in zapisz.items():
            p = self.sciezka(s); stare = open(p, "rb").read() if s in tu else None
            pisz(p, do_zapisu(e["tekst"].encode() if "tekst" in e else base64.b64decode(e["b64"]), stare)); oznacz_info(p); moje[s] = e
        for s in usun:
            p = self.sciezka(s); os.remove(p); moje[s] = inne[s]
            if os.path.exists(i := os.path.splitext(p)[0] + ".info"): os.remove(i)

        wyslane = sorted(s for s, e in moje.items() if s not in zapisz and s not in usun and (e.get("odcisk"), bool(e.get("usuniety"))) != ((baza.get(s) or {}).get("odcisk"), bool((baza.get(s) or {}).get("usuniety"))) and s in {**tu, **baza})
        zatrzymane = [] if self.wysyla() else sorted(s for s, e in moje.items() if not e.get("usuniety") and e["odcisk"] != (inne.get(s) or {}).get("odcisk"))
        if not self.wysyla(): wyslane = []
        m.zapisz(moj, self.pakuj(self.ust["id"], self.ust["nazwa"], moje if self.wysyla() else {}, wybrane if self.wysyla() else {}, self.ust.get("rola") or ""))
        self.stan = dict(kiedy=int(time.time()), folder=os.path.basename(self.profile), pliki={s: {k: e[k] for k in ("czas", "odcisk", "usuniety") if k in e} for s, e in moje.items()}, komputery=komputery)
        pisz(os.path.join(self.dane, "stan.json"), json.dumps(self.stan, ensure_ascii=False).encode())
        brakuje = {k: sorted({x for c in komputery for x in c["wybrane"].get(k, [])} - set(wybrane.get(k, []))) for k in ("printer", "filament")} if wybrane else {}
        return dict(stan="ok", kiedy=self.stan["kiedy"], pobrane=sorted(zapisz), usuniete=sorted(usun), wyslane=wyslane, zatrzymane=zatrzymane, konflikty=konflikty, pominiete=pominiete, uszkodzone=uszkodzone, komputery=komputery, razem=sum(not e.get("usuniety") for e in moje.values()), brakuje=brakuje)

    @staticmethod
    def waga(e): return e["czas"], e.get("odcisk", "")  # przy równym czasie każdy komputer wybierze to samo
    @staticmethod
    def tresc(b):
        try: return {"tekst": b.decode("utf-8")}
        except UnicodeDecodeError: return {"b64": base64.b64encode(b).decode()}
    def sciezka(self, s):
        if not bezpieczna(s): raise Blad("sciezka")
        return os.path.join(self.profile, *s.split("/"))

    # --- kopie na tym komputerze: działają od pierwszego uruchomienia, bez chmury i bez konta
    def kopia(self):
        """Zapisuje komplet profili, jeśli coś się zmieniło od ostatniej kopii. Zwraca liczbę plików."""
        if not os.path.isdir(self.profile): return 0
        pliki = {}
        for s in (tu := self.skanuj()[0]):
            with open(self.sciezka(s), "rb") as f: pliki[s] = dict(czas=tu[s][2], odcisk=tu[s][0], **self.tresc(f.read()))
        stan = skrot(json.dumps({s: [e["odcisk"], e.get("tekst", "")] for s, e in pliki.items()}, sort_keys=True).encode()); k = os.path.join(self.dane, "kopie"); os.makedirs(k, exist_ok=True)
        if pliki and self.ust.get("ostatnia_kopia") != stan:
            pisz(os.path.join(k, f"{int(time.time() * 1000)}-{len(pliki)}.json"), self.pakuj(self.ust["id"], self.ust["nazwa"], pliki, {})); self.ust["ostatnia_kopia"] = stan; self.zapisz_ust()
            for n in self._kopie()[40:]: os.remove(os.path.join(k, n))
        return len(pliki)

    def z_paczki(self, b):
        """Profile z ZIP-a zrobionego przez Orca Paczkę. Zwraca (ile zapisano, włączone drukarki i filamenty z tamtego komputera)."""
        try:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                o = json.loads(z.read("orca-paczka.json")); c = {}
                if o["program"] != "orca-paczka" or sum(i.file_size for i in z.infolist()) > 500_000_000: raise ValueError
                pliki = {}
                for s, suma in o["pliki"].items():
                    if s != "OrcaSlicer.conf" and not s.startswith("user/"): continue
                    t = z.read("dane/" + s)
                    if skrot(t) != suma: raise ValueError
                    pliki[s] = t
                if "OrcaSlicer.conf" in pliki: c = profil(re.sub(rb"\n?# MD5 checksum.*", b"", pliki["OrcaSlicer.conf"], flags=re.S)) or {}
                konto = str((c.get("app") or {}).get("preset_folder") or "default"); nowe = {}
                for f in ("default", konto):  # ważniejszy jest folder, z którego Orca tam korzystała
                    for s, t in pliki.items():
                        r = s.split("/", 2)
                        if len(r) == 3 and r[1] == f and bezpieczna(r[2]) and len(t) <= LIMIT: nowe[r[2]] = t
        except (KeyError, ValueError, TypeError, AttributeError, zipfile.BadZipFile, RuntimeError): raise Blad("paczka")
        if not nowe: raise Blad("pusta")
        with self.blokada:
            self.kopia(); tu, _p = self.skanuj(); ile = 0
            for s, t in nowe.items():
                if s in tu and tu[s][0] == do_wyslania(t)[1]: continue
                pisz(self.sciezka(s), t); oznacz_info(self.sciezka(s)); ile += 1
        return ile, dict(printer=[str(x.get("model")) for x in c.get("models") or [] if isinstance(x, dict)], filament=[str(x) for x in c.get("filaments") or []])

    def _kopie(self):
        k = os.path.join(self.dane, "kopie"); return sorted((n for n in (os.listdir(k) if os.path.isdir(k) else []) if re.fullmatch(r"\d{13}-\d+\.json", n)), reverse=True)
    def kopie(self): return [dict(id=n, kiedy=int(n[:13]) // 1000, ile=int(n[14:-5])) for n in self._kopie()]

    def przywroc(self, ident):
        """Przywraca profile z kopii. Nowszych profili, których w kopii nie ma, nie kasuje."""
        if ident not in self._kopie(): raise Blad("kopia")
        with self.blokada:
            with open(os.path.join(self.dane, "kopie", ident), "rb") as f: d = self.rozpakuj(f.read())
            if d is None: raise Blad("kopia")
            self.kopia(); tu, _p = self.skanuj(); ile = 0
            for s, e in d["pliki"].items():
                if s in tu and tu[s][0] == e["odcisk"]: continue
                pisz(self.sciezka(s), e["tekst"].encode() if "tekst" in e else base64.b64decode(e["b64"])); oznacz_info(self.sciezka(s)); ile += 1
        return ile


def znane_foldery():
    """Chmury, które już są na tym komputerze. Sprawdza tylko, czy folder istnieje."""
    d = os.path.expanduser("~"); w = [("iCloud Drive", d + "/Library/Mobile Documents/com~apple~CloudDocs"), ("iCloud Drive", d + "/iCloudDrive"), ("Dropbox", d + "/Dropbox"), ("Dropbox", d + "/Library/CloudStorage/Dropbox"), ("OneDrive", d + "/OneDrive"), ("OneDrive", d + "/Library/CloudStorage/OneDrive-Personal"), ("Google Drive", d + "/Google Drive"), ("Google Drive", "G:/My Drive"), ("Google Drive", "G:/Mój dysk"), ("Nextcloud", d + "/Nextcloud")]
    return [dict(nazwa=n, folder=os.path.normpath(p)) for n, p in w if os.path.isdir(p)]


# ---------------------------------------------------------------- część w OrcaSlicerze
if orca:
    HTML = '<!doctype html><html><meta charset="utf-8"><style>\n*{box-sizing:border-box}body{margin:0;padding:32px 24px;background:var(--orca-bg,#fff);color:var(--orca-fg,#222);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}main{max-width:760px;margin:auto}\nh1{font-size:26px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 8px}p{margin:4px 0}.c{opacity:.68}.r{display:flex;align-items:center;gap:12px;padding:12px 0;border-top:1px solid var(--orca-border,#ccc)}.r>div{flex:1;min-width:0;overflow-wrap:anywhere}\nbutton{font:inherit;font-weight:600;color:inherit;background:transparent;border:1px solid var(--orca-border,#bbb);border-radius:8px;padding:8px 16px;cursor:pointer}button.g{background:var(--orca-accent,#009688);border-color:transparent;color:#fff}button:disabled{opacity:.5;cursor:default}button:focus-visible,input:focus-visible{outline:2px solid var(--orca-accent,#009688);outline-offset:2px}\ninput[type=text]{font:inherit;color:inherit;background:transparent;border:1px solid var(--orca-border,#bbb);border-radius:8px;padding:8px 12px;flex:1;min-width:0}#stan{font-size:18px;font-weight:600;margin:20px 0 4px}label{display:flex;gap:10px;align-items:center;margin-top:14px}details{margin-top:8px}.uw{border:1px solid #d0342c;border-radius:8px;padding:14px 16px}summary{cursor:pointer}\n</style><main><h1>Orca Sync</h1><p class="c" id="opis"></p><div id="stan" role="status"></div><div id="szcz" class="c"></div><div id="akcje" style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap"></div><input type="file" id="zip" accept=".zip" hidden><div id="gdzie"></div><div id="komp"></div><div id="kopie"></div><div id="ryzyko"></div></main><script>\nlet D={},J="en",pyt=0;const T=(e,p)=>J=="pl"?p:e,$=i=>document.getElementById(i),w=o=>orca.postMessage(o);\nfunction e(t,o={},...d){const x=document.createElement(t);for(const k in o)k in x?x[k]=o[k]:x.setAttribute(k,o[k]);d.flat().forEach(q=>q!=null&&x.append(q));return x}\nconst b=(n,f,g)=>e("button",{className:g?"g":"",onclick:f,disabled:!!D.pracuje},n),r=(a,c,...x)=>e("div",{className:"r"},e("div",{},e("div",{},a),c?e("div",{className:"c"},c):null),...x);\nconst kiedy=s=>s?new Date(s*1000).toLocaleString(J,{dateStyle:"medium",timeStyle:"short"}):"";\nconst BL={brak:["Choose where to sync","Wybierz miejsce synchronizacji"],folder:["Cloud folder not found. Check that the cloud app is running","Nie znaleziono folderu w chmurze. Sprawdź, czy program chmury działa"],siec:["The device is not responding. Check that it is on and in the same network","Urządzenie nie odpowiada. Sprawdź, czy jest włączone i w tej samej sieci"],odmowa:["Access denied by the device","Urządzenie odmówiło dostępu"],adres:["Invalid address","Nieprawidłowy adres"],profile:["Profile folder not found. Save any profile first","Nie znaleziono folderu z profilami. Najpierw zapisz dowolny profil"],wersja:["Another computer uses a newer Orca Sync. Update the plugin here","Inny komputer ma nowszą wersję Orca Sync. Zaktualizuj wtyczkę tutaj"],kopia:["This backup is damaged","Ta kopia jest uszkodzona"],paczka:["This is not a valid Orca Paczka ZIP file","To nie jest prawidłowy plik ZIP z Orca Paczki"],pusta:["There are no own profiles in this file","W tym pliku nie ma własnych profili"]};\nfunction lista(n,a){return a&&a.length?e("details",{},e("summary",{},`${n}: ${a.length}`),...a.map(x=>e("div",{},x.replace(/\\.json$/,"").replace(/^filament\\//,T("Filament: ","Filament: ")).replace(/^process\\//,T("Process: ","Proces: ")).replace(/^machine\\//,T("Printer: ","Drukarka: "))))):null}\nasync function zip(f){if(!f)return;const a=new Uint8Array(await f.arrayBuffer()),K=300000;for(let i=0,nr=0;i<a.length||!nr;i+=K,nr++){let s="";const c=a.subarray(i,i+K);for(let j=0;j<c.length;j+=8192)s+=String.fromCharCode(...c.subarray(j,j+8192));w({co:"paczka",nr,tekst:btoa(s),koniec:i+K>=a.length})}}\nfunction rysuj(){const u=D.ust||{},v=D.wynik||{};document.documentElement.lang=J;\n$("opis").textContent=T("All your filament, process and printer profiles, safe and the same everywhere.","Wszystkie Twoje filamenty, procesy i drukarki: bezpieczne i takie same wszędzie.");\nlet s="",c=[];if(D.pracuje)s=T("Syncing...","Synchronizowanie...");else if(v.stan=="blad"){const m=BL[v.powod];s=m?T(...m):T("Sync failed","Synchronizacja nie powiodła się");if(v.opis)c=[v.opis]}\nelse if(v.stan=="pozwolenie"){s=T("Waiting for permission","Oczekiwanie na zgodę");c=[T("OrcaSlicer asks whether the plugin may use this place. Choose Yes; it asks only the first time.","OrcaSlicer pyta, czy wtyczka może korzystać z tego miejsca. Wybierz „Tak”. Zapyta tylko za pierwszym razem.")]}\nelse if(v.stan=="pytanie"){s=v.kto=="tu"?T(`${v.ile} profiles are missing on this computer`,`Na tym komputerze brakuje ${v.ile} profili`):T(`Another computer deleted ${v.ile} profiles`,`Na innym komputerze usunięto ${v.ile} profili`);c=[T("Nothing has been changed. Confirm only if you deleted them on purpose.","Nic jeszcze nie zmieniono. Potwierdź tylko, jeśli to było celowe.")]}\nelse if(v.stan=="wczytano"){s=v.ile?T(`Profiles loaded from ZIP: ${v.ile}`,`Wczytano profile z ZIP: ${v.ile}`):T("All profiles from the ZIP are already here","Wszystkie profile z ZIP już tu są");c=[lista(T("Printers enabled on that computer","Drukarki włączone na tamtym komputerze"),v.wlaczone.printer),lista(T("Filaments enabled on that computer","Filamenty włączone na tamtym komputerze"),v.wlaczone.filament)]}\nelse if(v.stan=="przywrocono")s=T(`Profiles restored: ${v.ile}`,`Przywrócono profile: ${v.ile}`);else if(v.stan=="ok")s=T("Everything is in sync","Wszystko zsynchronizowane");\nelse s=D.blad_kopii?T("Backup failed","Kopia nie powiodła się"):D.razem?T(`Profiles backed up on this computer: ${D.razem}`,`Profile zapisane na tym komputerze: ${D.razem}`):T("No own profiles yet. They will be saved automatically","Nie masz jeszcze własnych profili. Zapiszą się same");\nif(D.blad_kopii&&!v.stan)c=[D.blad_kopii];$("stan").textContent=s;\nif(v.restart)c.push(e("p",{},e("b",{},T("Restart OrcaSlicer to see the changes.","Uruchom OrcaSlicera ponownie, aby zobaczyć zmiany."))));\nif(v.stan=="ok"){c.push(`${T("Profiles","Profile")}: ${v.razem} · ${kiedy(v.kiedy)}`,lista(T("Received","Pobrane"),v.pobrane),lista(T("Sent","Wysłane"),v.wyslane),lista(T("Changed only here, not sent","Zmienione tylko tutaj, niewysłane"),v.zatrzymane),lista(T("Deleted","Usunięte"),v.usuniete),lista(T("Changed in two places, the newer version was kept","Zmienione w dwóch miejscach, została nowsza wersja"),v.konflikty),lista(T("Skipped files","Pominięte pliki"),v.pominiete),lista(T("Printers enabled on another computer but not here","Drukarki włączone na innym komputerze, a tu nie"),(v.brakuje||{}).printer),lista(T("Filaments enabled on another computer but not here","Filamenty włączone na innym komputerze, a tu nie"),(v.brakuje||{}).filament))}\n$("szcz").replaceChildren(...c.filter(x=>x!=null));\n$("akcje").replaceChildren(...(u.rodzaj?[b(T("Sync now","Synchronizuj"),()=>w({co:"sync"}),1)]:[]),...(v.stan=="pytanie"?[b(T("Delete them everywhere","Usuń je wszędzie"),()=>w({co:"zgoda"}))]:[]),b(T("Back up now","Zrób kopię"),()=>w({co:"kopia"}),!u.rodzaj),b(T("Load from ZIP","Wczytaj z ZIP"),()=>$("zip").click()));\nconst g=[e("h2",{},T("Sync between computers","Synchronizacja między komputerami"))];\nif(u.rodzaj){g.push(r(u.rodzaj=="folder"?T("Cloud folder","Folder w chmurze"):T("Printer or Cranberry OS","Drukarka lub Cranberry OS"),u.rodzaj=="folder"?u.folder:u.adres,b(T("Change","Zmień"),()=>w({co:"zmien"}))));\ng.push(e("label",{},e("input",{type:"checkbox",checked:u.auto!==false,onchange:x=>w({co:"auto",tak:x.target.checked})}),T("Sync automatically","Synchronizuj automatycznie")));const ni=e("input",{type:"text",value:u.nazwa||"","aria-label":T("Name of this computer","Nazwa tego komputera")});ni.onchange=()=>w({co:"nazwa",nazwa:ni.value});g.push(e("div",{className:"r"},e("div",{},T("Name of this computer","Nazwa tego komputera")),ni))}\nelse{g.push(e("p",{className:"c"},T("Optional. Choose the same place on every computer.","Opcjonalnie. Na każdym komputerze wybierz to samo miejsce.")));\n(D.foldery||[]).forEach(f=>g.push(r(f.nazwa,f.folder,b(T("Use","Użyj"),()=>w({co:"zapisz",rodzaj:"folder",folder:f.folder})))));\nconst p=(et,ph,rodz,k)=>{const i=e("input",{type:"text",placeholder:ph,"aria-label":et});i.id="p-"+k;return e("div",{className:"r"},e("div",{},et),i,b(T("Use","Użyj"),()=>i.value.trim()&&w({co:"zapisz",rodzaj:rodz,[k]:i.value})))};\ng.push(p(T("Other folder","Inny folder"),T("Full path","Pełna ścieżka"),"folder","folder"),p(T("Printer or Cranberry OS","Drukarka lub Cranberry OS"),"cranberry.local","moonraker","adres"))}\nif(u.rola=="cranberry"&&u.rodzaj)g.splice(1,0,e("p",{className:"c"},u.wysylanie?T("This computer receives and sends profiles.","Ten komputer odbiera i wysyła profile."):T("This computer only receives profiles. To move changes back, pack them into a ZIP: Settings → Add-ons.","Ten komputer tylko odbiera profile. Zmiany przeniesiesz z powrotem plikiem ZIP: Ustawienia → Dodatki.")));\n$("gdzie").replaceChildren(...g);\nconst cr=u.rola=="cranberry",wl=cr?u.wysylanie:u.od_cranberry,ry=[];\nif(u.rodzaj&&(cr||wl||(v.komputery||[]).some(x=>x.rola=="cranberry"))){const n=cr?T("Send profiles from this computer","Wysyłaj profile z tego komputera"):T("Accept profiles from Cranberry OS","Przyjmuj profile z Cranberry OS"),op=cr?T("Off by default. Other computers must also allow it.","Domyślnie wyłączone. Drugi komputer też musi na to pozwolić."):T("Off by default. Cranberry OS must also allow sending.","Domyślnie wyłączone. Cranberry OS też musi mieć włączone wysyłanie.");\nry.push(e("h2",{},T("Danger zone","Strefa ryzyka")),pyt?e("div",{className:"uw",role:"alert"},e("b",{},T("Are you sure?","Czy na pewno?")),e("p",{},cr?T("Changes and deletions made here can change or delete profiles on your other computers.","Zmiany i usunięcia zrobione tutaj mogą zmienić albo usunąć profile na innych komputerach."):T("Changes and deletions made on Cranberry OS can change or delete profiles on this computer. A backup is made first.","Zmiany i usunięcia zrobione na Cranberry OS mogą zmienić albo usunąć profile na tym komputerze. Najpierw powstanie kopia.")),e("div",{style:"display:flex;gap:10px;margin-top:12px;flex-wrap:wrap"},b(T("Cancel","Anuluj"),()=>{pyt=0;rysuj()}),b(T("Turn on anyway","Włącz mimo to"),()=>{pyt=0;w({co:"ryzyko",tak:true})}))):r(n,op,b(wl?T("Turn off","Wyłącz"):T("Turn on","Włącz"),()=>{if(wl)w({co:"ryzyko",tak:false});else{pyt=1;rysuj()}})))}\n$("ryzyko").replaceChildren(...ry);\nconst k=v.komputery||[];$("komp").replaceChildren(...(k.length?[e("h2",{},T("Other computers","Inne komputery")),...k.map(x=>r(x.nazwa,x.rola=="cranberry"&&!x.ile?`${T("Receives only","Tylko odbiera")} · ${kiedy(x.kiedy)}`:`${T("Profiles","Profile")}: ${x.ile} · ${x.wstrzymany?T("not accepted","nieprzyjmowane")+" · ":""}${kiedy(x.kiedy)}`))]:[]));\nconst h=D.kopie||[];$("kopie").replaceChildren(e("h2",{},T("Backups on this computer","Kopie na tym komputerze")),e("p",{className:"c"},T("Made automatically whenever something changes. Restoring does not delete newer profiles.","Powstają same po każdej zmianie. Przywracanie nie usuwa nowszych profili.")),...h.map(x=>r(kiedy(x.kiedy),`${T("Profiles","Profile")}: ${x.ile}`,b(T("Restore","Przywróć"),()=>w({co:"przywroc",id:x.id})))),e("p",{className:"c",style:"overflow-wrap:anywhere;margin-top:12px"},D.gdzie||""))}\norca.onMessage(d=>{const f=document.activeElement;if(f&&f.tagName=="INPUT"&&f.type=="text"&&f.value&&!d.pracuje&&!d.wynik.stan)return;D=d;J=(d.jezyk||navigator.language||"en").slice(0,2)=="pl"?"pl":"en";rysuj()});$("zip").onchange=x=>{zip(x.target.files[0]);x.target.value=""};document.ondragover=x=>x.preventDefault();document.ondrop=x=>{x.preventDefault();zip(x.dataTransfer.files[0])};w({co:"stan"});\n</script></html>\n'

    class Strona(orca.pages.PagesPluginCapabilityBase):
        def get_name(self): return "Orca Sync"

        def on_load(self):
            self.sync = None; self.praca = threading.Event(); self.koniec = threading.Event(); self.budzik = 0; self.wynik = {}; self.wybrane = {}; self.razem = 0; self.blad_kopii = ""; self.jezyk = ""; self.odmowy = 0; self.ponow = 0
            dane = orca.host.plugin.storage(); self.katalog = os.path.dirname(os.path.dirname(os.path.dirname(dane))); self.dane = dane
            self.przygotuj(); self.watek = threading.Thread(target=self.petla, daemon=True); self.watek.start()

        def przygotuj(self):
            """Folder z profilami: ten, z którego Orca naprawdę korzysta (konto albo „default”)."""
            uz = os.path.join(self.katalog, "user"); folder = None; self.wybrane = {}
            try:
                i = orca.host.app_info(); f = getattr(orca.host, "app_language", None)  # app_language jest dopiero w nowszych Orkach
                self.jezyk = str(f() if f else i.get("language") or ""); b = orca.host.preset_bundle()
                for rodzaj, zb in (("filament", b.filaments), ("process", b.prints), ("printer", b.printers)):
                    nazwy = []
                    for i in range(zb.size()):
                        x = zb.preset(i)
                        if x.is_system and x.is_visible: nazwy.append(x.name)
                        elif x.is_user() and x.file and not folder:
                            r = os.path.relpath(str(x.file), uz).replace(os.sep, "/")
                            if not r.startswith(".."): folder = r.split("/")[0]
                    self.wybrane[rodzaj] = nazwy
            except RuntimeError: pass  # przy starcie Orca jeszcze na to nie pozwala; pełna wiedza przychodzi z okna wtyczki
            except Exception: print("Orca Sync:", traceback.format_exc(), file=sys.stderr)
            if not folder:
                f = [x for x in (os.listdir(uz) if os.path.isdir(uz) else []) if os.path.isdir(os.path.join(uz, x))]; folder = max(f, key=lambda x: (x != "default", os.path.getmtime(os.path.join(uz, x)))) if f else "default"
            cel = os.path.join(uz, folder)
            if self.sync is None or self.sync.profile != cel and not self.praca.is_set(): self.sync = Sync(self.dane, cel)

        def petla(self):
            nast = 0; self.zrob_kopie()  # od razu po włączeniu wtyczki, zanim użytkownik cokolwiek ustawi
            self.koniec.wait(6)
            while not self.koniec.is_set():
                if self.budzik and time.time() > self.budzik: self.zrob_kopie(); nast = 0; self.budzik = 0
                if self.ponow and self.zgody() != self.ponow: self.ponow = 0; self.uruchom()  # użytkownik właśnie się zgodził
                if self.sync.ust.get("auto", True) and not self.odmowy and self.sync.ust.get("rodzaj") and time.time() > nast: nast = time.time() + 600; self.uruchom()
                self.koniec.wait(2)

        def zgody(self):
            """Orca zapisuje zgody obok wtyczki. Zmiana tego pliku znaczy, że odpowiedź już padła."""
            try: return os.path.getmtime(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".install_state.json"))
            except OSError: return 1

        def zrob_kopie(self):
            try: self.razem = self.sync.kopia(); self.blad_kopii = ""
            except Exception as e: self.blad_kopii = f"{type(e).__name__}: {e}"; print("Orca Sync:", traceback.format_exc(), file=sys.stderr)
            self.wyslij()

        def uruchom(self, zgoda=False):
            if self.praca.is_set(): return
            self.praca.set(); self.wyslij()
            try:
                self.wynik = self.sync.synchronizuj(zgoda, self.wybrane); n = len(self.wynik.get("pobrane", [])) + len(self.wynik.get("usuniete", []))
                if n: self.wynik["restart"] = True
                self.odmowy = 0
            except PermissionError:  # Orca właśnie pyta użytkownika o zgodę, więc zaraz próbujemy ponownie
                self.odmowy += 1; self.wynik = dict(stan="pozwolenie"); self.ponow = self.zgody()
            except Blad as e: self.wynik = dict(stan="blad", powod=str(e))
            except Exception as e: print("Orca Sync:", traceback.format_exc(), file=sys.stderr); self.wynik = dict(stan="blad", powod="inny", opis=f"{type(e).__name__}: {e}")
            finally: self.praca.clear(); self.wyslij()

        def on_lifecycle_event(self, z, _k):
            if z == orca.LifecycleEvent.PresetSaved: self.przygotuj(); self.budzik = time.time() + 5  # chwilę po zapisaniu profilu

        def on_unload(self): self.koniec.set()

        def wyslij(self):
            u = self.sync.ust
            j = self.jezyk
            try: self.post_message(dict(jezyk=str(j).lower()[:2], pracuje=self.praca.is_set(), wynik=self.wynik, ust={k: u.get(k) for k in ("rodzaj", "folder", "adres", "nazwa", "auto", "rola", "wysylanie", "od_cranberry")}, foldery=znane_foldery(), kiedy=self.sync.stan.get("kiedy"), kopie=self.sync.kopie()[:15], razem=self.razem, blad_kopii=self.blad_kopii, gdzie=os.path.join(self.dane, "kopie")))
            except Exception: pass  # strona nie jest jeszcze otwarta

        def on_message(self, d):
            if isinstance(d, str): d = json.loads(d)
            co = d.get("co"); u = self.sync.ust
            if co == "zapisz":
                rodz = d.get("rodzaj")
                if rodz == "folder" and d.get("folder"): u.update(rodzaj=rodz, folder=str(d["folder"]).strip().strip('"\''))
                elif rodz == "moonraker" and d.get("adres"): u.update(rodzaj=rodz, adres=str(d["adres"]).strip())
                if str(d.get("nazwa") or "").strip(): u["nazwa"] = str(d["nazwa"]).strip()[:40]
                self.sync.zapisz_ust(); co = "sync"
            if co == "stan": self.przygotuj()
            if co == "nazwa" and str(d.get("nazwa") or "").strip(): u["nazwa"] = str(d["nazwa"]).strip()[:40]; self.sync.zapisz_ust()
            if co == "auto": u["auto"] = bool(d.get("tak")); self.sync.zapisz_ust()
            if co == "ryzyko": u["wysylanie" if u.get("rola") == "cranberry" else "od_cranberry"] = d.get("tak") is True; self.sync.zapisz_ust(); co = "sync"
            if co == "zmien": u["rodzaj"] = None; self.sync.zapisz_ust(); self.wynik = {}
            if co == "kopia": self.przygotuj(); self.zrob_kopie(); return
            if co == "paczka":  # strona przysyła plik w kawałkach
                if d.get("nr") == 0: self.czesci = []
                self.czesci.append(str(d.get("tekst") or ""))
                if sum(map(len, self.czesci)) > 140_000_000: self.czesci = []; self.wynik = dict(stan="blad", powod="paczka"); self.wyslij(); return
                if not d.get("koniec"): return
                try: self.przygotuj(); ile, wl = self.sync.z_paczki(base64.b64decode("".join(self.czesci))); self.wynik = dict(stan="wczytano", ile=ile, restart=ile > 0, wlaczone=wl); self.budzik = time.time() + 2
                except Blad as e: self.wynik = dict(stan="blad", powod=str(e))
                except ValueError: self.wynik = dict(stan="blad", powod="paczka")
                self.czesci = []
            if co == "przywroc":
                try: self.wynik = dict(stan="przywrocono", ile=self.sync.przywroc(str(d.get("id"))), restart=True)
                except Blad as e: self.wynik = dict(stan="blad", powod=str(e))
            if co in ("sync", "zgoda"): self.przygotuj(); self.odmowy = 0; threading.Thread(target=self.uruchom, args=(co == "zgoda",), daemon=True).start(); return
            self.wyslij()

        def get_ui(self): return HTML

    @orca.plugin
    class OrcaSync(orca.base):
        def register_capabilities(self):
            u = {}  # przy wybranej drukarce Orca pyta raz o cały adres, a nie o każdy plik
            try: u = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin_data", "orca_sync", "ustawienia.json"), encoding="utf-8"))
            except (OSError, ValueError): pass
            host = re.sub(r"^https?://", "", str(u.get("adres") or "")).split("/")[0].split(":")[0] if u.get("rodzaj") == "moonraker" else ""
            orca.request_permissions(threading=True, network_http=["http://" + host] if host else [])
            orca.register_capability(Strona)

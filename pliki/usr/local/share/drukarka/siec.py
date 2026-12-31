#!/usr/bin/python3
"""Pilnuje drukarek w sieci.

Każda drukarka ma na tym komputerze stały port (7126, 7127...). Ekran i Orca łączą się zawsze z nim, a ten program
przekazuje połączenie tam, gdzie drukarka jest teraz. Gdy router zmieni jej adres, sam ją odnajduje po numerze karty sieciowej.
"""
import asyncio, ipaddress, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wspolne as w
t = w.t

CO_ILE, PROBY = float(os.environ.get("CRANBERRY_CO_ILE", 15)), 2
SIECI = os.environ.get("CRANBERRY_SIECI")  # tylko do testów


def pisz(t): print(t, flush=True)


async def polecenie(*p):
    try:
        x = await asyncio.create_subprocess_exec(*p, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); return (await asyncio.wait_for(x.communicate(), 15))[0].decode(errors="replace")
    except (OSError, asyncio.TimeoutError): return ""


async def sieci():
    """Domowe sieci, do których podłączony jest ten komputer. Wielkich i publicznych nie przeszukujemy."""
    if SIECI: return [ipaddress.ip_network(s) for s in SIECI.split(",")]
    wynik = []
    for m in re.finditer(r"inet (\d+\.\d+\.\d+\.\d+/\d+)", await polecenie("ip", "-4", "-o", "addr", "show", "scope", "global")):
        s = ipaddress.ip_interface(m[1]).network
        if s.is_private and s.prefixlen >= 22 and s not in wynik: wynik.append(s)
    return wynik


async def mac(ip):
    m = re.search(r"lladdr ([0-9a-f:]{17})", await polecenie("ip", "neigh", "show", ip)); return m[1] if m else ""


async def zapytaj(ip, port, sciezka="/server/info", limit=4.0):
    """Zwraca odpowiedź Moonrakera albo None. Inne programy na tym porcie są pomijane."""
    pis = None
    try:
        async with asyncio.timeout(limit):
            czyt, pis = await asyncio.open_connection(ip, port)
            pis.write(f"GET {sciezka} HTTP/1.0\r\nHost: {ip}\r\nConnection: close\r\n\r\n".encode()); await pis.drain()
            dane = b""
            while len(dane) < 200_000:
                k = await czyt.read(65536)
                if not k: break
                dane += k
        glowa, _, tresc = dane.partition(b"\r\n\r\n")
        if b" 401 " in glowa.split(b"\r\n")[0] + b" ": return {"wymaga_logowania": True}
        r = json.loads(tresc); r = r.get("result", r) if isinstance(r, dict) else None
        return r if isinstance(r, dict) and ("klippy_state" in r or "hostname" in r or "klippy_connected" in r) else None
    except (OSError, ValueError, asyncio.TimeoutError, UnicodeError): return None
    finally:
        if pis: pis.close()


async def skanuj(port=w.PORT):
    """Wszystkie Moonrakery w domowej sieci: [(ip, mac, nazwa)]."""
    kolejka = asyncio.Semaphore(80); wlasne = set(re.findall(r"inet (\d+\.\d+\.\d+\.\d+)", await polecenie("ip", "-4", "-o", "addr"))) if not SIECI else set()
    async def jeden(ip):
        async with kolejka:
            try:
                async with asyncio.timeout(0.9): _c, p = await asyncio.open_connection(ip, port)
                p.close()
            except (OSError, asyncio.TimeoutError): return None
        if not await zapytaj(ip, port): return None
        i = await zapytaj(ip, port, "/printer/info") or {}; return ip, await mac(ip), str(i.get("hostname") or "Drukarka")
    adresy = [str(a) for s in await sieci() for a in s.hosts() if str(a) not in wlasne]
    return [x for x in await asyncio.gather(*map(jeden, adresy)) if x]


class Most:
    """Stały port na tym komputerze, za którym stoi jedna drukarka."""
    def __init__(self, d): self.d, self.serwer, self.bledy, self.stan, self.opis, self.szukano, self.polaczenia = d, None, 0, "sprawdzam", "", 0, set()

    async def start(self):
        try: self.serwer = await asyncio.start_server(self.klient, "0.0.0.0", self.d["lokalny"])
        except OSError as e: self.stan, self.opis = "blad", t(f"Port {self.d['lokalny']} is already in use", f"Port {self.d['lokalny']} jest zajęty"); pisz(f"{self.d['nazwa']}: {e}")

    async def klient(self, c1, p1):
        z = asyncio.current_task(); self.polaczenia.add(z); p2 = None
        try:
            async with asyncio.timeout(6): c2, p2 = await asyncio.open_connection(self.d["ip"], self.d.get("port", w.PORT))
            async def tloczy(c, p):
                try:
                    while k := await c.read(65536): p.write(k); await p.drain()
                except (OSError, ConnectionError): pass
                finally:
                    try: p.write_eof() if p.can_write_eof() else None
                    except (OSError, RuntimeError): pass
            zad = [asyncio.create_task(tloczy(c1, p2)), asyncio.create_task(tloczy(c2, p1))]
            try: await asyncio.wait(zad, return_when=asyncio.FIRST_COMPLETED); await asyncio.wait(zad, timeout=5)
            finally: [x.cancel() for x in zad]
        except (OSError, asyncio.TimeoutError): self.bledy += 1
        finally: self.polaczenia.discard(z); p1.close(); p2 and p2.close()

    async def stop(self):
        if self.serwer: self.serwer.close()
        for z in list(self.polaczenia): z.cancel()


class Pilnuje:
    def __init__(self): self.mosty, self.lista_z = {}, None

    async def wczytaj(self):
        """Uwzględnia zmiany na liście bez restartu programu."""
        try: z = os.stat(w.LISTA).st_mtime_ns
        except OSError: z = 0
        if z == self.lista_z: return
        self.lista_z = z; nowe = {d["lokalny"]: d for d in w.drukarki()}
        for p in list(self.mosty):
            if p not in nowe: await self.mosty.pop(p).stop()
        for p, d in nowe.items():
            if p in self.mosty: self.mosty[p].d = d
            else: self.mosty[p] = Most(d); await self.mosty[p].start()

    def zapamietaj(self, m, **zmiany):
        """Dopisuje nowy adres, nie gubiąc tego, co w międzyczasie zmienił ktoś w ustawieniach."""
        lista = w.drukarki()
        for d in lista:
            if d["lokalny"] == m.d["lokalny"]: d.update(zmiany); m.d = d
        w.zapisz_drukarki(lista); self.lista_z = os.stat(w.LISTA).st_mtime_ns

    async def sprawdz(self, m):
        if m.serwer is None: await m.start()
        if m.serwer is None: return
        r = await zapytaj(m.d["ip"], m.d.get("port", w.PORT)); obcy = False
        if r:
            nr = await mac(m.d["ip"])
            if m.d.get("mac") and nr and nr != m.d["mac"]: obcy = True  # pod starym adresem siedzi już inna drukarka
            elif nr and not m.d.get("mac"): self.zapamietaj(m, mac=nr)
        if r and not obcy:
            if m.stan == "szukam": pisz(f"{m.d['nazwa']}: znowu działa")
            k = r.get("klippy_state", ""); m.bledy = 0
            m.stan, m.opis = ("dziala", "") if k in ("ready", "") else ("uwaga", {"startup": t("Klipper is starting", "Klipper się uruchamia"), "shutdown": t("Klipper has stopped. See the message on the Klipper screen", "Klipper zatrzymany. Szczegóły na ekranie Klippera"), "error": t("Klipper reports an error", "Klipper zgłasza błąd"), "disconnected": t("Klipper is not running", "Klipper nie działa")}.get(k, k))
            if r.get("wymaga_logowania"): m.stan, m.opis = "uwaga", t("Authentication required. Add this computer to trusted clients in the printer's Moonraker", "Wymagane uwierzytelnienie. Dodaj ten komputer do zaufanych w Moonrakerze drukarki")
            return
        m.bledy += 1
        if m.bledy < PROBY and not obcy: return
        if m.stan != "szukam": pisz(f"{m.d['nazwa']}: nie odpowiada pod {m.d['ip']}, szukam"); m.stan, m.szukano = "szukam", 0
        m.opis = t("Not responding. Searching the network. Check that the printer is on", "Brak odpowiedzi. Trwa wyszukiwanie w sieci. Sprawdź, czy drukarka jest włączona")
        # pierwsze próby szybko, potem coraz rzadziej, żeby nie męczyć sieci
        if time.monotonic() < m.szukano: return
        m.szukano = time.monotonic() + min(300, CO_ILE * 2 ** min(m.bledy - PROBY, 6))
        await self.odnajdz(m)

    async def odnajdz(self, m):
        if not await sieci(): m.opis = t("No network connection", "Brak połączenia z siecią"); return
        zn = await skanuj(m.d.get("port", w.PORT)); inne = {x.d["ip"] for x in self.mosty.values() if x is not m and x.stan == "dziala"}
        if m.d.get("mac"): pasuje = [x for x in zn if x[1] == m.d["mac"]]
        else:  # numeru karty nie znamy, więc zgadujemy tylko wtedy, gdy jest jedna możliwość
            pasuje = [x for x in zn if x[0] not in inne]; pasuje = pasuje if len(pasuje) == 1 else []
        if pasuje:
            ip, nr, _n = pasuje[0]; stary = m.d["ip"]; self.zapamietaj(m, ip=ip, mac=nr or m.d.get("mac", "")); m.bledy, m.stan, m.opis = 0, "dziala", t(f"Address changed to {ip}. Updated automatically", f"Nowy adres: {ip}. Zaktualizowano automatycznie")
            pisz(f"{m.d['nazwa']}: adres zmienił się z {stary} na {ip}, naprawione")

    def zapisz_stan(self):
        try: w.zapisz(w.STAN, json.dumps([dict(nazwa=m.d["nazwa"], ip=m.d["ip"], lokalny=m.d["lokalny"], stan=m.stan, opis=m.opis) for m in self.mosty.values()], ensure_ascii=False))
        except OSError as e: pisz(f"stan: {e}")

    async def petla(self):
        while True:
            try: await self.wczytaj(); await asyncio.gather(*(self.sprawdz(m) for m in self.mosty.values())); self.zapisz_stan()
            except Exception as e: pisz(f"nieoczekiwany błąd, działam dalej: {type(e).__name__}: {e}")
            for _ in range(max(1, int(CO_ILE))):  # szybka reakcja na zmianę listy
                await asyncio.sleep(min(1, CO_ILE))
                try: z = os.stat(w.LISTA).st_mtime_ns
                except OSError: z = 0
                if z != self.lista_z: break


if __name__ == "__main__":
    if sys.argv[1:] == ["szukaj"]: print(json.dumps([dict(ip=i, mac=m, nazwa=n) for i, m, n in asyncio.run(skanuj())], ensure_ascii=False))
    else: asyncio.run(Pilnuje().petla())

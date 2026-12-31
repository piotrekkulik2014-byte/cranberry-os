"""Udaje drukarki, które psują się na różne sposoby, i sprawdza, czy Cranberry sobie radzi. Uruchom: python3 testy/test_siec.py"""
import asyncio, json, os, sys, tempfile
T = tempfile.mkdtemp(); os.environ.update(CRANBERRY_USTAWIENIA=T, CRANBERRY_STAN=T + "/stan.json", CRANBERRY_EKRAN=T + "/ekran.conf", CRANBERRY_CFG=T + "/printer.cfg", CRANBERRY_CO_ILE="0.2", CRANBERRY_SIECI="127.0.9.0/28")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../pliki/usr/local/share/drukarka"))
import siec, wspolne as w
P = 17125; w.PORT = P; MACI = {}
async def udawany_mac(ip): return MACI.get(ip, "")
siec.mac = udawany_mac; siec.skanuj.__defaults__ = (P,)

async def drukarka(ip, tryb="dobra", kto="ender", port=P):
    async def obsluz(c, p):
        try:
            z = await c.readuntil(b"\r\n\r\n")
            if tryb == "wisi": await asyncio.sleep(30)
            if tryb == "smieci": p.write(b"\x00\xff" * 50)
            elif tryb == "router": p.write(b"HTTP/1.0 200 OK\r\n\r\n<html>router</html>")
            elif tryb == "logowanie": p.write(b"HTTP/1.0 401 Unauthorized\r\n\r\n{}")
            else: p.write(b"HTTP/1.0 200 OK\r\n\r\n" + json.dumps({"result": {"klippy_connected": True, "klippy_state": "ready" if tryb == "dobra" else tryb, "hostname": kto}}).encode())
            await p.drain()
        except (OSError, asyncio.IncompleteReadError): pass
        finally: p.close()
    return await asyncio.start_server(obsluz, ip, port)
async def zgas(s): s.close(); await asyncio.sleep(.05)
async def przez(port):
    r = await siec.zapytaj("127.0.0.1", port); return (r or {}).get("hostname")
ile = 0
def ok(co, warunek):
    global ile; ile += 1; print(("  ok   " if warunek else "  ŹLE  ") + co)
    if not warunek: sys.exit(1)

async def main():
    g = siec.Pilnuje()
    async def raz(n=1):
        for _ in range(n): await g.wczytaj(); await asyncio.gather(*(g.sprawdz(m) for m in g.mosty.values())); g.zapisz_stan(); await asyncio.sleep(.02)
    async def az(stan, port=7126):
        for _ in range(60):
            await raz()
            if g.mosty[port].stan == stan: return True
            await asyncio.sleep(.1)
        return False
    MACI["127.0.9.2"] = "aa:aa:aa:aa:aa:01"; s = await drukarka("127.0.9.2"); w.dodaj("Ender", "127.0.9.2", port=P); await raz()
    ok("działa i zapamiętała numer karty", g.mosty[7126].stan == "dziala" and w.drukarki()[0]["mac"].endswith("01"))
    ok("stały port przekazuje do drukarki", await przez(7126) == "ender")
    await zgas(s); await raz(); ok("jedna zgubiona odpowiedź to jeszcze nie alarm", g.mosty[7126].stan == "dziala")
    ok("wyłączona drukarka: szukam", await az("szukam")); ok("port bez drukarki nie zawiesza ekranu", await asyncio.wait_for(przez(7126), 8) is None)
    MACI["127.0.9.7"] = MACI.pop("127.0.9.2"); s = await drukarka("127.0.9.7"); ok("nowy adres znaleziony sam", await az("dziala") and w.drukarki()[0]["ip"] == "127.0.9.7"); ok("ten sam port działa dalej", await przez(7126) == "ender")
    # pod stary adres wchodzi obca drukarka, a nasza przenosi się gdzie indziej
    await zgas(s); MACI["127.0.9.7"] = "bb:bb:bb:bb:bb:02"; obca = await drukarka("127.0.9.7", kto="obca"); MACI["127.0.9.9"] = "aa:aa:aa:aa:aa:01"; s = await drukarka("127.0.9.9")
    await az("szukam"); ok("nie pomyliła się z obcą drukarką", await az("dziala") and w.drukarki()[0]["ip"] == "127.0.9.9" and await przez(7126) == "ender")
    await zgas(s); await zgas(obca)
    for t in ("wisi", "smieci", "router"):
        MACI["127.0.9.9"] = "aa:aa:aa:aa:aa:01"; s = await drukarka("127.0.9.9", t); ok(f"dziwna odpowiedź ({t}) nie wywraca programu", await az("szukam")); await zgas(s)
    for t in ("shutdown", "error", "startup", "logowanie"):
        s = await drukarka("127.0.9.9", t); g.mosty[7126].stan = "sprawdzam"; await raz(); ok(f"stan {t}: czytelna wskazówka", g.mosty[7126].stan == "uwaga" and len(g.mosty[7126].opis) > 5); await zgas(s)
    s = await drukarka("127.0.9.9"); await az("dziala"); MACI["127.0.9.4"] = "cc:cc:cc:cc:cc:03"; s2 = await drukarka("127.0.9.4", kto="druga"); w.dodaj("Ender", "127.0.9.4", port=P); await raz(2)
    ok("dwie drukarki naraz, każda ma swój port i nazwę", await przez(7126) == "ender" and await przez(7127) == "druga" and w.drukarki()[1]["nazwa"] == "Ender 2")
    zn = await siec.skanuj(); ok("szukanie znajduje obie", {x[0] for x in zn} == {"127.0.9.4", "127.0.9.9"})
    ok("ponowne dodanie nie robi duplikatu", w.dodaj("Coś", "127.0.9.4", "cc:cc:cc:cc:cc:03", port=P)["lokalny"] == 7127 and len(w.drukarki()) == 2)
    w.usun("Ender 2"); await raz(); ok("usunięta drukarka zwalnia port", 7127 not in g.mosty and await przez(7127) is None)
    open(w.LISTA, "w").write("{zepsute"); await raz(); ok("zepsuta lista nie wywraca programu", g.mosty == {})
    open(w.LISTA, "w").write('[1, {"nazwa": "x"}, null]'); await raz(); ok("bzdurne wpisy są pomijane", w.drukarki() == [])
    # ustawienia ekranu
    os.remove(w.LISTA); open(w.EKRAN, "w").write("[printer Ender]\nmoonraker_host: 192.168.50.10\nmoonraker_port: 7125\n\n[main]\nlanguage: pl\nwidth: 10\n\n[printer Drukarka]\nmoonraker_host: 127.0.0.1\nmoonraker_port: 7125\n\n#~# --- auto\n#~# [main]\n#~# theme = z-bolt\n")
    open(w.CFG, "w").write("[mcu]\nserial: /tmp/klipper_host_mcu\n"); w.przejmij_reczne(); w.ustaw_ekran(); t = open(w.EKRAN).read()
    ok("ręcznie dopisany Ender przeniesiony na listę", w.drukarki()[0]["ip"] == "192.168.50.10"); ok("ekran łączy się ze stałym portem", "moonraker_port: 7126" in t and "192.168" not in t)
    ok("pusta drukarka zniknęła, a reszta ustawień została", "[printer Drukarka]" not in t and "width: 10" in t and "#~# theme = z-bolt" in t); ok("drugi raz nic nie zmienia", w.ustaw_ekran() is False)
    open(w.CFG, "w").write("[mcu]\nserial: /dev/serial/by-id/x\n"); w.ustaw_ekran(); ok("prawdziwa płyta USB wraca na listę", "[printer Drukarka]" in open(w.EKRAN).read())
    os.remove(w.EKRAN); w.ustaw_ekran(); ok("brakujący plik ekranu zostaje odtworzony", "[main]" in open(w.EKRAN).read()); ok("niebezpieczne znaki w nazwie", w.czysta_nazwa("a]\n[x") == "ax" and w.czysta_nazwa("///") != "")
    print(f"\nWszystkie {ile} testów przeszło.")
asyncio.run(main())

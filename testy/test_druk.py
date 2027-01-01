"""Postęp druku i kamera: logika i prawdziwe połączenia z udawaną drukarką. python3 testy/test_druk.py"""
import http.server, json, os, sys, tempfile, threading, time
T = tempfile.mkdtemp(); os.environ.update(CRANBERRY_USTAWIENIA=T, CRANBERRY_CFG=T + "/brak.cfg")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../pliki/usr/local/share/drukarka"))
import druk, kamera, wspolne as w
w.JEZYK = "pl"; ile = zle = 0
def ok(co, tak):
    global ile, zle; ile += 1; zle += not tak; print("ok " if tak else "ZLE", co)
def odp(st, p=0, trwa=0, plik="a/model.gcode"): return dict(status=dict(print_stats=dict(state=st, print_duration=trwa, filename=plik), virtual_sdcard=dict(progress=p)))

S = druk.stan
ok("czas do końca", S(odp("printing", .25, 900))[2] == 2700); ok("na początku bez zgadywania", S(odp("printing", .01, 300))[2] is None)
ok("dziwna odpowiedź", S({}) == ("", 0.0, None, "") and S(dict(status=dict(print_stats=None)))[0] == "")
ok("napis", druk.napis({1: S(odp("printing", .25, 900))}) == "25% · 45 min"); ok("godziny", druk.czas(3900) == "1 h 05 min"); ok("nic nie drukuje", druk.napis({1: S(odp("standby"))}) == "")
ok("pauza i druga drukarka", druk.napis({1: S(odp("printing", .5, 900)), 2: S(odp("paused", .1, 90))}) == "10% · pauza  (+1)")
a, b = S(odp("printing", .99, 900)), S(odp("complete", 1, 910)); ok("koniec druku", druk.zmiana("Ender", a, b) == ("Druk skończony", "Ender · model", True))
ok("bez wiadomości po starcie, anulowaniu i dwa razy", druk.zmiana("E", None, b) is None and druk.zmiana("E", b, b) is None and druk.zmiana("E", a, S(odp("cancelled"))) is None)
ok("błąd", druk.zmiana("E", a, S(odp("error")))[0] == "Druk przerwany przez błąd")

ok("adresy kamery", kamera.adresy("10.0.0.5", [dict(stream_url="/webcam/?action=stream"), dict(stream_url="http://obcy.example/x"), dict(stream_url="http://127.0.0.1:8080/?action=stream"), None]) == ["http://10.0.0.5/webcam/?action=stream", "http://10.0.0.5:8080/?action=stream"])
J = lambda n: b"\xff\xd8\xff" + n + b"\xff\xd9"; cz = [b"--x\r\n\r\n" + J(b"1")[:4], J(b"1")[4:] + J(b"2") + J(b"3")[:3], J(b"3")[3:], b""]
ok("obrazy ze strumienia", list(kamera.klatki(lambda _n, i=iter(cz): next(i))) == [J(b"2"), J(b"3")])

stan = dict(d=odp("printing", .5, 600), polaczen=0)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        if self.path == "/cam":  # kamera, która po dwóch obrazach się urywa
            stan["polaczen"] += 1; self.send_response(200); self.end_headers(); self.wfile.write(J(b"a")); self.wfile.flush(); time.sleep(.05); self.wfile.write(J(b"b")); return
        d = dict(webcams=[dict(stream_url=f"http://127.0.0.1:{PORT}/cam")]) if "webcams" in self.path else stan["d"]
        d = json.dumps(dict(result=d)).encode(); self.send_response(200); self.end_headers(); self.wfile.write(d)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); PORT = srv.server_port; threading.Thread(target=srv.serve_forever, daemon=True).start()
w.zapisz_drukarki([dict(nazwa="Ender", ip="127.0.0.1", lokalny=PORT)]); pasek, wiad = [], []
p = druk.Pilnuj(pasek.append, lambda *x: wiad.append(x)); p.sprawdz(); stan["d"] = odp("complete", 1, 1200); p.sprawdz(); p.sprawdz()
ok("pasek i jedna wiadomość", pasek == ["50% · 10 min", "", ""] and [x[0] for x in wiad] == ["Druk skończony"])
stan["d"] = odp("printing", .5, 600); p.sprawdz(); srv_port = w.drukarki()[0]; w.zapisz_drukarki([dict(srv_port, lokalny=PORT)]); dobry = druk.pobierz
druk.pobierz = lambda *_: 1 / 0; [p.sprawdz() for _ in range(4)]; ok("krótka przerwa nie miga", pasek[-1] == "50% · 10 min"); p.sprawdz(); ok("długa przerwa czyści pasek", pasek[-1] == ""); druk.pobierz = dobry
ob, kom = [], []; z = kamera.Zrodlo(("Ender", PORT, "127.0.0.1"), ob.append, kom.append); z.start(); time.sleep(4.5); z.koniec.set()
ok("kamera sama wraca", stan["polaczen"] >= 2 and len(ob) >= 2 and "ponownie" in kom[0]); n = stan["polaczen"]; time.sleep(4); ok("po zamknięciu nic nie pobiera", stan["polaczen"] == n)
print(f"{ile - zle}/{ile}"); sys.exit(bool(zle))

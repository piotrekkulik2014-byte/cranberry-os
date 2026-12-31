#!/usr/bin/python3
"""Mała przeglądarka z kartami i ulubionymi. Pliki .gcode trafiają prosto do drukarki, reszta do ~/Pobrane."""
import base64, html, json, os, subprocess, time, urllib.parse
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")  # działa też na starych kartach graficznych
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, WebKit2  # noqa

DOM = os.path.expanduser("~"); DANE = DOM + "/.local/share/przegladarka"; CACHE = DOM + "/.cache/przegladarka"
POBRANE, GCODE, ULU = DOM + "/Pobrane", DOM + "/printer_data/gcodes", DANE + "/ulubione.json"
SZUKAJ = "https://www.google.com/search?q="
START, MAX_KART = "cranberry:start", 8
DODATKI = {"kamera": ("Kamera", "Obraz z kamery USB na stronie drukarki. Domyślnie wyłączona.", "kamera"),
           "tryb-cichy": ("Tryb cichy", "Ogranicza procesor, żeby laptop mniej się grzał i hałasował.", "tryb-cichy")}
DOMYSLNE = [["Printables", "https://www.printables.com"], ["MakerWorld", "https://makerworld.com"], ["Thingiverse", "https://www.thingiverse.com"],
            ["YouTube", "https://www.youtube.com"], ["Klipper: pomoc", "https://www.klipper3d.org"], ["Wikipedia", "https://pl.wikipedia.org"]]
RYS = {"kostka": '<path d="M12 2.500 20.500 7v10L12 21.500 3.500 17V7zM3.500 7 12 11.500 20.500 7M12 11.500v10"/>', "warstwy": '<path d="m12 3 9 5-9 5-9-5zM3 12.500l9 5 9-5M3 17l9 5 9-5"/>',
       "ksztalty": '<circle cx="7.500" cy="7.500" r="4.500"/><path d="M13 21h8v-8h-8zM16.500 2.500 21 10h-9zM3 14l7 7M10 14l-7 7"/>', "film": '<rect x="2.500" y="5" width="19" height="14" rx="3.500"/><path d="m10 9 5 3-5 3z" fill="currentColor"/>',
       "klucz": '<path d="M14.500 6.500a4.500 4.500 0 0 1 5.700-1.200l-3 3 .5 2 2 .5 1.500-1.500a4.500 4.500 0 0 1-6 5L7 22l-4-4 8-8a4.500 4.500 0 0 1 3.500-3.500z"/>', "ksiazka": '<path d="M12 6c-2-1.700-5-2-9-2v14c4 0 7 .3 9 2 2-1.700 5-2 9-2V4c-4 0-7 .3-9 2zM12 6v14"/>',
       "strona": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5.500 5 12.500 0 18M12 3c-5 5.500-5 12.500 0 18"/>', "dodatki": '<path d="M4 8h5a2.500 2.500 0 1 1 5 0h5v5a2.500 2.500 0 1 0 0 5v3H4z"/>'}
IKONY = {"printables.com": "kostka", "makerworld.com": "warstwy", "thingiverse.com": "ksztalty", "youtube.com": "film", "klipper3d.org": "klucz", "wikipedia.org": "ksiazka"}
KOLORY = ["#ff6b81", "#ffb454", "#5fd3bc", "#7db6ff", "#c79bff", "#9ad66b"]
CSS = b"""window,box,notebook,notebook stack{background:#17131a} button{background:none;border:none;box-shadow:none;color:#f3e9ee;min-width:44px;min-height:42px;border-radius:10px}
button:hover{background:#2a2130} button:disabled{opacity:.35} .gwiazda{color:#ff5c7a} entry{background:#2a2130;color:#fff;border:none;box-shadow:none;border-radius:20px;min-height:38px;margin:6px;padding:0 16px;font-size:15px}
entry:focus{box-shadow:inset 0 0 0 2px #d8315b} label{color:#f3e9ee} notebook header{background:#0f0c11;border:none} notebook tab{background:none;border:none;padding:2px 4px 2px 12px;min-height:34px} notebook tab:checked{background:#17131a;box-shadow:inset 0 3px #d8315b}
notebook tab button{min-width:30px;min-height:30px;padding:0} progressbar trough,progressbar progress{min-height:3px;border:none;border-radius:0} progressbar trough{background:#17131a} progressbar progress{background:#d8315b}"""
STRONA = """<!doctype html><html lang=pl><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Start</title><style>
*{box-sizing:border-box}body{margin:0;background:#17131a;color:#f3e9ee;font:16px 'Noto Sans',sans-serif;padding:7vh 24px 40px}main{max-width:900px;margin:auto}h1{font-size:44px;margin:0 0 22px;font-weight:700}
form{margin:0 0 34px}input{width:100%%;font:inherit;font-size:19px;color:#fff;background:#2a2130;border:2px solid transparent;border-radius:30px;padding:16px 26px;outline:0}input:focus{border-color:#d8315b}
.k{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}.p{position:relative}a{color:inherit;text-decoration:none}.p>a:first-child{display:flex;align-items:center;gap:14px;background:#221a27;border-radius:16px;padding:18px;min-height:78px;font-weight:600;overflow-wrap:anywhere}
.p>a:first-child:active{background:#33283a}i{flex:none;width:42px;height:42px;border-radius:12px;display:grid;place-items:center;color:#17131a}i svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linejoin:round;stroke-linecap:round}i img{width:28px;height:28px;border-radius:5px}.u{position:absolute;right:0;top:0;padding:8px 13px;color:#a18fa8}
h2{font-size:18px;margin:36px 0 12px;display:flex;justify-content:space-between}h2 a{color:#ff8aa3;font-weight:400;font-size:15px}.l{display:flex;justify-content:space-between;gap:16px;padding:12px 2px;border-top:1px solid #2f2536;overflow-wrap:anywhere}.l span{color:#a18fa8;flex:none}</style><main>
<h1>%(czas)s</h1><form action="cranberry:szukaj"><input name=q placeholder="Szukaj w Google albo wpisz adres" autocomplete=off autofocus></form><div class=k>%(kafle)s</div><h2><span style="color:#a18fa8;font-weight:400">Gwiazdka obok adresu dodaje tu stronę</span><span><a href="%(tryb_u)s">%(tryb)s kafelki</a> &nbsp; <a href="cranberry:dodatki">Dodatki</a></span></h2>%(pobrane)s</main>"""


def wczytaj():
    try:
        with open(ULU, encoding="utf-8") as f: return [[str(n), str(u)] for n, u in json.load(f)]
    except (OSError, ValueError, TypeError): return [list(x) for x in DOMYSLNE]


def zapisz(lista):
    os.makedirs(DANE, exist_ok=True)
    with open(ULU + ".nowe", "w", encoding="utf-8") as f: json.dump(lista, f, ensure_ascii=False)
    os.replace(ULU + ".nowe", ULU)


def na_adres(t):
    """To, co wpisał użytkownik, zamienia na adres strony albo wyszukiwanie."""
    t = t.strip(); glowa = t.split("/")[0]
    if t.lower().startswith(("http://", "https://")): return t
    if " " not in t and (("." in glowa and not glowa.endswith(".")) or glowa.startswith("localhost")):
        return ("http://" if glowa.split(":")[0].endswith(".local") or glowa.startswith("localhost") or glowa.replace(".", "").replace(":", "").isdigit() else "https://") + t
    return SZUKAJ + urllib.parse.quote(t)


def wlaczony(usluga): return subprocess.run(["systemctl", "is-active", "-q", usluga]).returncode == 0


def przelacz(nazwa):
    """Dodatki to usługi z listy DODATKI. Znacznik w folderze domowym pamięta wybór po restarcie."""
    usluga = DODATKI[nazwa][2]; tak = not wlaczony(usluga); znak = f"{DOM}/.dodatek-{nazwa}"
    subprocess.run(["systemctl", "start" if tak else "stop", usluga], timeout=20)
    if tak: open(znak, "w").close()
    elif os.path.exists(znak): os.remove(znak)


def strona_dodatkow():
    w = "".join(f'<div class=l><div><b>{n}</b><br><span>{o}</span></div><a class=g href="cranberry:dodatek?co={k}">{"Wyłącz" if wlaczony(s) else "Włącz"}</a></div>' for k, (n, o, s) in DODATKI.items())
    styl = STRONA.split("<main>")[0].replace("%%", "%").replace("<title>Start", "<title>Dodatki").replace("</style>", ".l{align-items:center;padding:18px 2px}.g{flex:none;background:#d8315b;border-radius:22px;padding:12px 24px;font-weight:600}p{color:#a18fa8}</style>")
    return styl + "<main><h1>Dodatki</h1>" + w + "<p>Kolejne dodatki będą się tu pojawiać z GitHuba, gdy Cranberry OS dostanie swoje repozytorium.</p></main>"


def domena(u): return ".".join((urllib.parse.urlparse(u).hostname or "").split(".")[-2:])


def ikona(u):
    """Prawdziwa ikonka strony, jeśli już ją odwiedzono, a wcześniej nasz rysunek."""
    try:
        with open(f"{DANE}/ikony/{domena(u)}.png", "rb") as f: return f'<img alt="" src="data:image/png;base64,{base64.b64encode(f.read()).decode()}">'
    except OSError: return f'<svg viewBox="0 0 24 24">{RYS[IKONY.get(domena(u), "strona")]}</svg>'


def strona_startowa(edycja=False):
    kafle = ""
    for n, (nazwa, u) in enumerate(wczytaj()):
        usun = f'<a class=u href="cranberry:usun?n={n}">usuń</a>' if edycja else ""
        kafle += f'<div class=p><a href="{html.escape(u)}"><i style="background:{KOLORY[n % 6]}">{ikona(u)}</i>{html.escape(nazwa[:40])}</a>{usun}</div>'
    pliki = []
    for kat, gdzie in ((GCODE, "w drukarce"), (POBRANE, "w Pobranych")):
        if os.path.isdir(kat): pliki += [(e.stat().st_mtime, e.name, gdzie) for e in os.scandir(kat) if e.is_file() and not e.name.startswith(".")]
    wiersze = "".join(f"<div class=l>{html.escape(n)}<span>{g}</span></div>" for _t, n, g in sorted(pliki, reverse=True)[:6])
    return STRONA % dict(czas=time.strftime("%H:%M"), kafle=kafle, tryb="Zapisz" if edycja else "Zmień", tryb_u=START if edycja else "cranberry:zmien", pobrane="<h2>Ostatnie pliki</h2>" + wiersze if wiersze else "")


class Karta(Gtk.Box):
    def __init__(self, okno, powiazana=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL); self.okno = okno
        self.w = WebKit2.WebView(related_view=powiazana) if powiazana else WebKit2.WebView(web_context=okno.kontekst)
        u = self.w.get_settings(); u.set_enable_developer_extras(False); u.set_javascript_can_open_windows_automatically(False); u.set_enable_mediasource(True); u.set_media_playback_requires_user_gesture(True)
        self.pack_start(self.w, True, True, 0)
        self.tytul = Gtk.Label(label="Start", ellipsize=Pango.EllipsizeMode.END, width_chars=14, max_width_chars=14, xalign=0)
        zam = Gtk.Button(label="×"); zam.set_can_focus(False); zam.connect("clicked", lambda *_: okno.zamknij(self))
        self.naglowek = Gtk.Box(); self.naglowek.pack_start(self.tytul, True, True, 0); self.naglowek.pack_start(zam, False, False, 0); self.naglowek.show_all()
        for s in ("notify::uri", "notify::title", "notify::estimated-load-progress", "load-changed"): self.w.connect(s, lambda *_: okno.odswiez(self))
        self.w.connect("notify::favicon", self.zapisz_ikone); self.w.connect("create", self.nowe_okno); self.w.connect("decide-policy", self.decyzja); self.w.connect("web-process-terminated", self.padla); self.w.connect("load-failed", self.nieudana); self.w.connect("load-failed-with-tls-errors", lambda _w, u, *_: self.blad(u, "Ta strona ma nieprawidłowy certyfikat, więc ktoś może się pod nią podszywać."))
        self.w.connect("enter-fullscreen", lambda *_: okno.pelny(True)); self.w.connect("leave-fullscreen", lambda *_: okno.pelny(False))
        self.show_all()

    def nowe_okno(self, _w, a):
        """Nowe karty tylko po kliknięciu, więc wyskakujące reklamy się nie otwierają."""
        return self.okno.nowa(powiazana=self.w).w if a.is_user_gesture() and len(self.okno.karty()) < MAX_KART else None

    def zapisz_ikone(self, *_):
        obraz, u = self.w.get_favicon(), self.w.get_uri() or ""
        if obraz and domena(u) and any(domena(a) == domena(u) for _n, a in wczytaj()):
            try: os.makedirs(DANE + "/ikony", exist_ok=True); obraz.write_to_png(f"{DANE}/ikony/{domena(u)}.png")
            except (OSError, AttributeError): pass

    def padla(self, *_): self.okno.napis("Strona się zawiesiła. Odśwież ją.", 8)

    def nieudana(self, _w, _z, u, e):
        if e.matches(WebKit2.network_error_quark(), WebKit2.NetworkError.CANCELLED) or e.domain == "WebKitPolicyError" or e.code in (102, 204): return False
        return self.blad(u, "Sprawdź adres i połączenie z Wi-Fi. Strony z wirusami i dla dorosłych są tu blokowane.")

    def blad(self, u, opis):
        styl = STRONA.split("<main>")[0].replace("%%", "%").replace("<title>Start", "<title>Błąd")
        self.w.load_alternate_html(f'{styl}<main><h1>Nie udało się otworzyć strony</h1><p>{html.escape(opis)}</p><p style="color:#a18fa8;overflow-wrap:anywhere">{html.escape(u)}</p><p><a style="color:#ff8aa3;font-size:20px" href="{html.escape(u)}">Spróbuj ponownie</a></p></main>', u, None); return True

    def decyzja(self, _w, d, typ):
        if typ == WebKit2.PolicyDecisionType.RESPONSE:
            if not d.is_mime_type_supported(): d.download(); return True
        elif typ == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            cel = d.get_navigation_action().get_request().get_uri() or ""; schemat = cel.split(":")[0].lower()
            if schemat == "cranberry":  # polecenia ze strony startowej; zwykłe strony nie mogą ich użyć
                if cel != START and not (self.w.get_uri() or START).startswith("cranberry:"): d.ignore(); return True
                return self.polecenie(cel, d)
            if schemat not in ("http", "https", "about", "blob", "data"): d.ignore(); return True
        return False

    def polecenie(self, cel, d):
        co, _, reszta = cel[10:].partition("?"); q = urllib.parse.parse_qs(reszta)
        if co == "szukaj":
            d.ignore(); t = q.get("q", [""])[0]
            if t.strip(): GLib.idle_add(self.w.load_uri, na_adres(t))
            return True
        if co == "dodatek":
            d.ignore(); n = q.get("co", [""])[0]
            if n in DODATKI: przelacz(n)
            GLib.idle_add(self.w.load_uri, "cranberry:dodatki"); return True
        if co == "usun":
            d.ignore(); u = wczytaj(); n = q.get("n", [""])[0]
            if n.isdigit() and int(n) < len(u): u.pop(int(n)); zapisz(u)
            GLib.idle_add(self.w.load_uri, "cranberry:zmien"); return True
        return False


class Okno(Gtk.Window):
    def __init__(self):
        super().__init__(title="Internet"); self.maximize(); self.set_default_size(1000, 600)
        p = Gtk.CssProvider(); p.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 700)
        dane = WebKit2.WebsiteDataManager(base_data_directory=DANE, base_cache_directory=CACHE)
        dane.set_itp_enabled(True)  # mniej śledzenia między stronami
        self.kontekst = k = WebKit2.WebContext(website_data_manager=dane); k.connect("download-started", self.pobieranie)
        k.set_favicon_database_directory(CACHE + "/ikony"); k.set_cache_model(WebKit2.CacheModel.DOCUMENT_BROWSER); k.register_uri_scheme("cranberry", self.schemat)
        dane.get_cookie_manager().set_persistent_storage(DANE + "/ciasteczka", WebKit2.CookiePersistentStorage.SQLITE)
        pion = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.gora = g = Gtk.Box(); self.add(pion); pion.pack_start(g, False, False, 0)
        self.wstecz = self.b("go-previous-symbolic", "Wstecz", lambda *_: self.k.w.go_back()); self.dalej = self.b("go-next-symbolic", "Dalej", lambda *_: self.k.w.go_forward())
        self.laduj = self.b("view-refresh-symbolic", "Odśwież", lambda *_: self.k.w.stop_loading() if self.k.w.is_loading() else self.k.w.reload())
        self.b("go-home-symbolic", "Start", lambda *_: self.k.w.load_uri(START))
        self.adres = Gtk.Entry(placeholder_text="Szukaj w Google albo wpisz adres", input_purpose=Gtk.InputPurpose.URL); self.adres.connect("activate", self.idz); g.pack_start(self.adres, True, True, 0)
        self.adres.connect("focus-in-event", lambda e, _z: GLib.idle_add(e.select_region, 0, -1) and False)
        self.stan = Gtk.Label(no_show_all=True, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=34); g.pack_start(self.stan, False, False, 10)
        self.gwiazda = self.b("non-starred-symbolic", "Dodaj do ulubionych", self.ulubiona); self.b("list-add-symbolic", "Nowa karta", lambda *_: self.nowa(START))
        self.pasek = Gtk.ProgressBar(); pion.pack_start(self.pasek, False, False, 0)
        self.nb = Gtk.Notebook(show_border=False, scrollable=True, show_tabs=False); pion.pack_start(self.nb, True, True, 0); self.nb.connect("switch-page", lambda _n, k, _i: GLib.idle_add(self.odswiez, k))
        self.connect("destroy", Gtk.main_quit); self.connect("key-press-event", self.klawisz); self.show_all(); self.nowa(START)

    @property
    def k(self): return self.nb.get_nth_page(self.nb.get_current_page())
    def karty(self): return [self.nb.get_nth_page(i) for i in range(self.nb.get_n_pages())]

    def b(self, ikona, opis, co):
        x = Gtk.Button(image=Gtk.Image.new_from_icon_name(ikona, Gtk.IconSize.LARGE_TOOLBAR), tooltip_text=opis); x.set_can_focus(False); x.connect("clicked", co); self.gora.pack_start(x, False, False, 0); return x

    def schemat(self, z):
        t = (strona_dodatkow() if z.get_path() == "dodatki" else strona_startowa(z.get_path() == "zmien")).encode(); z.finish(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(t)), len(t), "text/html")

    def nowa(self, adres=None, powiazana=None):
        if len(self.karty()) >= MAX_KART: self.napis("Za dużo kart. Zamknij którąś.", 5); return self.k
        k = Karta(self, powiazana); n = self.nb.append_page(k, k.naglowek); self.nb.set_tab_reorderable(k, True); self.nb.set_show_tabs(n > 0); self.nb.set_current_page(n)
        if adres: k.w.load_uri(adres)
        return k

    def zamknij(self, k):
        if len(self.karty()) == 1: k.w.load_uri(START); return
        self.nb.remove_page(self.nb.page_num(k)); k.w.destroy(); self.nb.set_show_tabs(len(self.karty()) > 1)

    def idz(self, *_):
        if self.adres.get_text().strip(): self.k.w.load_uri(na_adres(self.adres.get_text())); self.k.w.grab_focus()

    def odswiez(self, k):
        u = k.w.get_uri() or ""; start = u.startswith(("cranberry:", "about:")) or not u
        k.tytul.set_text("Start" if start else k.w.get_title() or urllib.parse.urlparse(u).hostname or u)
        if k is not self.k: return False
        if not self.adres.has_focus(): self.adres.set_text("" if start else u)
        self.wstecz.set_sensitive(k.w.can_go_back()); self.dalej.set_sensitive(k.w.can_go_forward()); lad = k.w.is_loading()
        self.laduj.get_image().set_from_icon_name("process-stop-symbolic" if lad else "view-refresh-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        self.pasek.set_fraction(k.w.get_estimated_load_progress() if lad else 0)
        jest = any(a.rstrip("/") == u.rstrip("/") for _n, a in wczytaj()); self.gwiazda.set_sensitive(not start)
        self.gwiazda.get_image().set_from_icon_name("starred-symbolic" if jest else "non-starred-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        (self.gwiazda.get_style_context().add_class if jest else self.gwiazda.get_style_context().remove_class)("gwiazda"); return False

    def ulubiona(self, *_):
        u = self.k.w.get_uri() or ""; lista = wczytaj(); bez = [x for x in lista if x[1].rstrip("/") != u.rstrip("/")]
        if not u.startswith("http"): return
        if len(bez) == len(lista): bez.append([(self.k.w.get_title() or urllib.parse.urlparse(u).hostname or u)[:40], u]); self.napis("Dodano do ulubionych", 3)
        zapisz(bez); self.odswiez(self.k)

    def pelny(self, tak):
        self.gora.set_visible(not tak); self.pasek.set_visible(not tak); self.nb.set_show_tabs(not tak and len(self.karty()) > 1); return False

    def klawisz(self, _w, e):
        c = e.state & Gdk.ModifierType.CONTROL_MASK; z = Gdk.keyval_name(e.keyval).lower() if Gdk.keyval_name(e.keyval) else ""
        if z == "f5": self.k.w.reload(); return True
        if not c: return False
        if z == "t": self.nowa(START)
        elif z == "w": self.zamknij(self.k)
        elif z == "l": self.adres.grab_focus()
        elif z in ("plus", "equal", "kp_add"): self.k.w.set_zoom_level(min(3, self.k.w.get_zoom_level() + .1))
        elif z in ("minus", "kp_subtract"): self.k.w.set_zoom_level(max(.4, self.k.w.get_zoom_level() - .1))
        elif z == "0": self.k.w.set_zoom_level(1)
        else: return False
        return True

    def pobieranie(self, _k, d):
        d.blad = False
        def nieudane(*_): d.blad = True; self.napis("Nie udało się pobrać", 8)
        d.connect("decide-destination", self.cel); d.connect("notify::estimated-progress", lambda *_: self.napis(f"Pobieram {d.get_estimated_progress():.0%}"))
        d.connect("failed", nieudane); d.connect("finished", lambda *_: None if d.blad else self.napis("Plik jest już w drukarce" if GCODE in (d.get_destination() or "") else "Pobrano do folderu Pobrane", 7))

    def cel(self, d, nazwa):
        nazwa = os.path.basename((nazwa or "plik").replace("\\", "/")).lstrip(".")[:150] or "plik"
        kat = GCODE if nazwa.lower().endswith((".gcode", ".g", ".gco")) else POBRANE; os.makedirs(kat, exist_ok=True)
        baza, roz = os.path.splitext(nazwa); n = 1
        while os.path.exists(f"{kat}/{nazwa}"): nazwa = f"{baza}-{n}{roz}"; n += 1
        d.set_destination(GLib.filename_to_uri(f"{kat}/{nazwa}")); return True

    def napis(self, t, znika=0):
        self.stan.set_text(t); self.stan.show(); self.nr = nr = getattr(self, "nr", 0) + 1
        if znika: GLib.timeout_add_seconds(znika, lambda: (self.stan.hide() if nr == self.nr else None) or False)


if __name__ == "__main__":
    GLib.set_prgname("przegladarka"); Okno(); Gtk.main()

"""KlipperScreen z naszą zasadą: ostrzeżenia znikają same po 20 s, błędy czekają na dotknięcie. Uruchamiany z folderu KlipperScreen."""
import os, sys
sys.argv[0] = os.path.abspath("screen.py"); sys.path[0] = os.getcwd()
import screen  # noqa: E402
from gi.repository import GLib  # noqa: E402
CZAS = {1: 10, 2: 20}  # 1 = zwykła wiadomość, 2 = ostrzeżenie, 3 = błąd
oryginal = screen.KlipperScreen.show_popup_message


def pokaz(self, message, level=3, from_ws=False):
    stare = self.popup_message; wynik = oryginal(self, message, level, from_ws)
    if self.popup_message is not None and self.popup_message is not stare and self.popup_timeout is not None:
        GLib.source_remove(self.popup_timeout); self.popup_timeout = GLib.timeout_add_seconds(CZAS[level], self.close_popup_message) if level in CZAS else None
    return wynik


screen.KlipperScreen.show_popup_message = pokaz
if __name__ == "__main__": screen.main()

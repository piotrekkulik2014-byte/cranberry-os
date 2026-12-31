#!/bin/bash
# Aktualizuje działającego Cranberry OS. Uruchom na nim: sudo bash aktualizuj.sh
set -e; cd "$(dirname "$0")"
[ -e /etc/drukarka/wersja ] || { echo "To nie jest Cranberry OS."; exit 1; }
if curl -s -m 3 'http://127.0.0.1:7125/printer/objects/query?print_stats' | grep -qE '"state": ?"(printing|paused)"'; then echo "Trwa wydruk. Uruchom mnie po nim."; exit 1; fi
echo "[1/4] Kopia obecnej wersji"
K=/var/lib/cranberry/kopia-$(tr -dc '0-9.' < /etc/drukarka/wersja); mkdir -p "$K"
(cd pliki && find . -type f) | while read -r f; do [ -e "/$f" ] && cp --parents -a "/$f" "$K/" || true; done
cp -a /home/drukarka/printer_data/config "$K/config" 2>/dev/null || true
echo "[2/4] Dźwięk i filmy (ok. 100 MB z internetu)"
export DEBIAN_FRONTEND=noninteractive
DZWIEK=tak; { apt-get update -q >/dev/null 2>&1 && apt-get install -y -q --no-install-recommends alsa-utils alsa-ucm-conf firmware-sof-signed gstreamer1.0-alsa gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav glib-networking adwaita-icon-theme >/dev/null 2>/tmp/apt-blad; } || { DZWIEK=nie; echo "  Nie udało się pobrać. Reszta zadziała, a dźwięk doda się, gdy uruchomisz mnie jeszcze raz."; }
echo "[3/4] Nowe pliki"
cp -r --remove-destination --no-preserve=ownership pliki/. /; rm -f /etc/systemd/system/ssh.socket.d/bez-ssh-z-pendrive.conf
echo "Cranberry OS $(cat WERSJA)" > /etc/drukarka/wersja; printf '\nCranberry OS %s. Wpisz: drukarka   (lista prostych poleceń)\n\n' "$(cat WERSJA)" > /etc/motd
C=/home/drukarka/printer_data/config/printer.cfg
sed -i 's|^serial:.*PODLACZ-PLYTE.*|serial: /tmp/klipper_host_mcu|' "$C"
[ -x /usr/local/share/drukarka/klipper-mcu ] || bash budowa/klipper-mcu.sh
echo "[4/4] Uruchamiam"
systemctl daemon-reload; udevadm control --reload; udevadm trigger --subsystem-match=backlight --action=add
systemctl enable -q klipper-mcu dodatki; systemctl restart systemd-resolved polkit klipper-mcu; sleep 2; if ! resolvectl query archive.ubuntu.com >/dev/null 2>&1; then rm -f /etc/systemd/resolved.conf.d/cranberry.conf; systemctl restart systemd-resolved; echo "  Blokada niebezpiecznych stron nie działa w tej sieci, więc ją pomijam."; fi
systemctl reset-failed nginx 2>/dev/null || true; systemctl restart nginx klipper moonraker
amixer -q -M sset Master 60% unmute 2>/dev/null || true; amixer -q sset Speaker unmute 2>/dev/null || true; amixer -q sset PCM 100% unmute 2>/dev/null || true; alsactl store 2>/dev/null || true
systemctl restart dodatki ekran
echo; echo "Gotowe, to jest Cranberry OS $(cat WERSJA)."; [ $DZWIEK = tak ] || echo "Bez dźwięku: sprawdź internet i uruchom aktualizację ponownie."

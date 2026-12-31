#!/bin/bash
# Aktualizuje działającego Cranberry OS. Uruchom na nim: sudo bash aktualizuj.sh
set -e; cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Uruchom przez sudo."; exit 1; }
[ -e /etc/drukarka/wersja ] || { echo "To nie jest Cranberry OS."; exit 1; }
if curl -s -m 3 'http://127.0.0.1:7125/printer/objects/query?print_stats' | grep -qE '"state": ?"(printing|paused)"'; then echo "Trwa wydruk. Uruchom mnie po nim."; exit 1; fi
echo "[1/4] Kopia obecnej wersji"
V=/var/lib/cranberry; STARA=$(tr -dc '0-9.' < /etc/drukarka/wersja); mkdir -p $V
if [ "$STARA" != "$(cat WERSJA)" ]; then
  K=kopia-$STARA; rm -rf "/var/lib/cranberry/kopia-$STARA"; mkdir -p "$V/$K"; (cd pliki && find . -type f | sed 's|^\./||'; echo etc/drukarka/wersja) > "$V/$K.pliki"
  while read -r f; do if [ -e "/$f" ]; then cp --parents -a "/$f" "$V/$K/"; fi; done < "$V/$K.pliki"; echo "$K" > $V/poprzednia
fi
cp -a /home/drukarka/printer_data/config "$V/ustawienia-$(date +%F-%H%M)"
echo "[2/4] Dźwięk, filmy i biblioteki (za pierwszym razem ok. 150 MB)"
export DEBIAN_FRONTEND=noninteractive
DZWIEK=tak; { apt-get update -q >/dev/null 2>&1 && apt-get install -y -q --no-install-recommends alsa-utils alsa-ucm-conf firmware-sof-signed gstreamer1.0-alsa gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-gl mesa-va-drivers va-driver-all libgl1 libglu1-mesa libosmesa6 libegl1 libsecret-1-0 gnu-efi x11-utils gir1.2-vte-2.91 libwebkit2gtk-4.1-0 glib-networking adwaita-icon-theme >/dev/null 2>/tmp/apt-blad; } || { DZWIEK=nie; echo "  Nie udało się pobrać. Reszta zadziała, a dźwięk doda się, gdy uruchomisz mnie jeszcze raz."; }
echo "[3/4] Nowe pliki"
cp -r --remove-destination --no-preserve=ownership pliki/. /; rm -f /etc/systemd/system/ssh.socket.d/bez-ssh-z-pendrive.conf
echo "Cranberry OS $(cat WERSJA)" > /etc/drukarka/wersja; printf '\nCranberry OS %s. Wpisz: drukarka   (lista prostych poleceń)\n\n' "$(cat WERSJA)" > /etc/motd
C=/home/drukarka/printer_data/config/printer.cfg
sed -i 's|^serial:.*PODLACZ-PLYTE.*|serial: /tmp/klipper_host_mcu|' "$C"
[ -x /usr/local/share/drukarka/klipper-mcu ] || bash budowa/klipper-mcu.sh
echo "[4/4] Uruchamiam"
systemctl daemon-reload; bash budowa/szybciej.sh
if grep -q '^GRUB_DISTRIBUTOR="Cranberry OS"' /etc/default/grub; then sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=0/;s/^GRUB_RECORDFAIL_TIMEOUT=.*/GRUB_RECORDFAIL_TIMEOUT=3/' /etc/default/grub; grep -q "^export LC_ALL=C" /etc/default/grub || echo "export LC_ALL=C" >> /etc/default/grub; update-grub >/dev/null 2>&1 || true; fi
[ -e $V/cichy-start ] || { update-initramfs -u >/dev/null 2>&1 && touch $V/cichy-start; }  # GRUB też ma nie pisać po ekranie
/usr/local/sbin/szybki-start przygotuj || true
udevadm control --reload; udevadm trigger --subsystem-match=backlight --action=add
systemctl enable -q klipper-mcu dodatki siec-drukarek napraw.timer aktualizacja-sprawdz.timer; systemctl restart systemd-resolved polkit klipper-mcu; sleep 2; if ! resolvectl query archive.ubuntu.com >/dev/null 2>&1; then rm -f /etc/systemd/resolved.conf.d/cranberry.conf; systemctl restart systemd-resolved; echo "  Blokada niebezpiecznych stron nie działa w tej sieci, więc ją pomijam."; fi
systemctl reset-failed nginx 2>/dev/null || true; systemctl restart nginx klipper moonraker
[ -e $V/dzwiek ] || { rm -f /home/drukarka/.asoundrc; touch $V/dzwiek; }
/usr/local/sbin/dzwiek || true
runuser -u drukarka -- env HOME=/home/drukarka python3 -c 'import sys; sys.path.insert(0, "/usr/local/share/drukarka"); import wspolne as w; w.przejmij_reczne(); w.ustaw_ekran()' || true
systemctl restart siec-drukarek dodatki ekran; systemctl start napraw.timer aktualizacja-sprawdz.timer
echo; echo "Gotowe, to jest Cranberry OS $(cat WERSJA)."; [ $DZWIEK = tak ] || echo "Bez dźwięku: sprawdź internet i uruchom aktualizację ponownie."

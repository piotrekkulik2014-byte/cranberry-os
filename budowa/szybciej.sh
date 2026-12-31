#!/bin/bash
# Wyłącza zbędne części Linuksa (lista: wylaczone.txt) i kompiluje ekran ładowania. Używane przy budowie i przy aktualizacji.
L="$(dirname "$0")/wylaczone.txt"; S=/var/lib/cranberry/wylaczone.txt; mkdir -p /var/lib/cranberry
nazwy(){ sed -n "s/^$1 \+//p" "$2" 2>/dev/null | sort -u; }
# co było wyłączone, a zniknęło z listy, wraca
for u in $(comm -13 <(nazwy usluga "$L") <(nazwy usluga $S)); do systemctl unmask -q "$u" 2>/dev/null; systemctl preset -q "$u" 2>/dev/null; done
for u in $(nazwy usluga "$L"); do case $u in *.timer|*.socket) systemctl stop -q "$u" 2>/dev/null;; esac; systemctl mask -q "$u" 2>/dev/null; systemctl reset-failed -q "$u" 2>/dev/null; done
{ echo "# robi to Cranberry, lista w budowa/wylaczone.txt"; nazwy sterownik "$L" | sed 's/^/blacklist /'; } > /etc/modprobe.d/cranberry.conf
cp "$L" $S
systemctl disable -q ssh.socket 2>/dev/null; systemctl enable -q ekran-startowy szybki-start tryb-instalatora
# partycja startowa nie wstrzymuje włączania systemu, nawet uszkodzona
[ -e /etc/fstab ] && sed -i -E 's|^(\S+\s+/boot/efi\s+vfat\s+)umask=0077\S*(\s+)0\s+[01]|\1umask=0077,nofail,x-systemd.device-timeout=60\20 0|' /etc/fstab
chmod 440 /etc/sudoers.d/cranberry; chown root:root /etc/sudoers.d /etc/sudoers.d/cranberry; chmod 755 /etc/sudoers.d
python3 -m compileall -q /usr/local/share/drukarka   # inaczej Python tłumaczyłby te pliki przy każdym włączeniu
bash /usr/local/share/cranberry-start/zbuduj.sh

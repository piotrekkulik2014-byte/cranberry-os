#!/bin/bash
# ustawienia końcowe (wewnątrz obrazu)
set -e; export LC_ALL=C
groupadd -f moonraker-admin; usermod -aG moonraker-admin drukarka
ln -sfn /etc/nginx/sites-available/drukarka /etc/nginx/sites-enabled/default; chmod 755 /home/drukarka
systemctl enable klipper-mcu klipper moonraker ekran dodatki siec-drukarek napraw.timer aktualizacja-sprawdz.timer instalator klucze-ssh nginx ssh.service NetworkManager avahi-daemon systemd-timesyncd >/dev/null 2>&1
systemctl disable kamera ustreamer ssh.socket >/dev/null 2>&1 || true
systemctl mask getty@tty1.service systemd-networkd.service systemd-networkd.socket systemd-networkd-wait-online.service NetworkManager-wait-online.service sleep.target suspend.target hibernate.target hybrid-sleep.target apt-daily.timer apt-daily-upgrade.timer casper-md5check.service >/dev/null 2>&1
systemctl set-default multi-user.target >/dev/null 2>&1
printf 'export USERNAME="drukarka"\nexport USERFULLNAME="Drukarka"\nexport HOST="cranberry"\nexport BUILD_SYSTEM="Ubuntu"\nexport FLAVOUR="drukarka"\n' > /etc/casper.conf
mkdir -p /etc/netplan; printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > /etc/netplan/01-nm.yaml; chmod 600 /etc/netplan/01-nm.yaml
touch /etc/NetworkManager/conf.d/10-globally-managed-devices.conf
echo cranberry > /etc/hostname; echo "Cranberry OS $(cat /tmp/budowa/WERSJA)" > /etc/drukarka/wersja
rm -f /etc/ssh/ssh_host_*_key /etc/ssh/ssh_host_*_key.pub; chmod -x /etc/update-motd.d/* 2>/dev/null || true
printf '\nCranberry OS. Wpisz: drukarka   (lista prostych poleceń)\n\n' > /etc/motd
find /home/drukarka ! -user drukarka -exec chown -h drukarka:drukarka {} +
bash /tmp/budowa/szybciej.sh

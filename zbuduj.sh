#!/bin/bash
# Buduje cranberry-os-WERSJA.iso od zera. Potrzebuje Ubuntu 24.04, ok. 10 GB miejsca i internetu.
#   sudo ./zbuduj.sh
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; W=$(cat WERSJA); ISO="$PWD/cranberry-os-$W.iso"
[ "$(id -u)" = 0 ] || { echo "Uruchom przez sudo."; exit 1; }
[ -e praca ] && { echo "Folder praca już istnieje. Usuń go, jeśli chcesz budować od zera."; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update -q; apt-get install -y -q debootstrap xorriso squashfs-tools grub-pc-bin grub-common mtools dosfstools git curl unzip
mkdir -p praca/system praca/iso; R="$PWD/praca/system"; cd praca

posprzataj(){ for m in dev/pts dev sys proc; do if mountpoint -q "$R/$m"; then umount "$R/$m" || umount -l "$R/$m"; fi; done; }
trap posprzataj EXIT
w_systemie(){ # polecenie wewnątrz budowanego systemu; -u: jako zwykły użytkownik
  local U=(); [ "$1" = -u ] && { U=(--userspec=1000:1000 --groups=1000); shift; }
  local P=(); [ -n "${CRANBERRY_CA:-}" ] && P=(http_proxy="${http_proxy:-}" https_proxy="${https_proxy:-}" SSL_CERT_FILE=/tmp/budowa/ca.pem REQUESTS_CA_BUNDLE=/tmp/budowa/ca.pem PIP_CERT=/tmp/budowa/ca.pem)
  env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin TERM=dumb "${P[@]}" chroot "${U[@]}" "$R" "$@"
}

echo "== 1/6 podstawa Ubuntu"
debootstrap --variant=minbase --components=main,restricted,universe noble "$R" http://archive.ubuntu.com/ubuntu > podstawa.log
for m in proc sys dev dev/pts; do mount --bind "/$m" "$R/$m"; done
install -D -m 644 ../pliki/etc/dpkg/dpkg.cfg.d/drukarka "$R/etc/dpkg/dpkg.cfg.d/drukarka"
mkdir "$R/tmp/budowa"; cp ../budowa/*.sh ../WERSJA "$R/tmp/budowa/"; if [ -n "${CRANBERRY_CA:-}" ]; then cp -L "$CRANBERRY_CA" "$R/tmp/budowa/ca.pem"; fi; chmod -R a+rX "$R/tmp/budowa"
rm -f "$R/etc/resolv.conf"; cp -L /etc/resolv.conf "$R/etc/resolv.conf"

echo "== 2/6 pakiety"; w_systemie bash /tmp/budowa/1-pakiety.sh > pakiety.log 2>&1 || { tail -30 pakiety.log; exit 1; }
echo "== 3/6 Klipper"
while read -r nazwa adres wersja; do
  git clone -q "$adres" "$R/home/drukarka/$nazwa"; git -C "$R/home/drukarka/$nazwa" reset -q --hard "$wersja"
done < ../budowa/wersje.txt
curl -fsSL -o "$R/tmp/mainsail.zip" https://github.com/mainsail-crew/mainsail/releases/latest/download/mainsail.zip
chown -R 1000:1000 "$R/home/drukarka"; w_systemie -u bash /tmp/budowa/2-klipper.sh > klipper.log 2>&1 || { tail -30 klipper.log; exit 1; }
w_systemie bash /tmp/budowa/klipper-mcu.sh
echo "== 4/6 przeglądarka i dźwięk"; w_systemie bash /tmp/budowa/3-przegladarka.sh > przegladarka.log 2>&1 || { tail -30 przegladarka.log; exit 1; }
echo "== 5/6 Cranberry"
cp -r --no-preserve=ownership ../pliki/. ../pliki-startowe/. "$R/"; w_systemie bash /tmp/budowa/4-ustawienia.sh > ustawienia.log 2>&1 || { tail -30 ustawienia.log; exit 1; }
posprzataj
rm -rf "${R:?}/tmp/budowa" "${R:?}/tmp/mainsail.zip" "${R:?}/home/drukarka/.cache" "${R:?}/root/.cache" "${R:?}/usr/sbin/policy-rc.d" "${R:?}/var/lib/dbus/machine-id"
: > "$R/etc/machine-id"; ln -sfn ../run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"

echo "== 6/6 ISO"
mkdir -p iso/{casper,boot/grub,EFI/BOOT,.disk}; cp "$R"/boot/vmlinuz-*-generic iso/casper/vmlinuz; cp "$R"/boot/initrd.img-*-generic iso/casper/initrd
du -sbx "$R" | cut -f1 > iso/casper/filesystem.size; mksquashfs "$R" iso/casper/filesystem.squashfs -comp zstd -Xcompression-level "${POZIOM:-19}" -b 1M -noappend -quiet -no-progress
echo "Cranberry OS $W" > iso/.disk/info; cp ../budowa/grub.cfg iso/boot/grub/grub.cfg
S="$R/usr/lib/shim"; if [ -e "$S/shimx64.efi.signed" ]; then cp -L "$S/shimx64.efi.signed" iso/EFI/BOOT/BOOTX64.EFI; else cp -L "$S/shimx64.efi.signed.latest" iso/EFI/BOOT/BOOTX64.EFI; fi
cp "$S/mmx64.efi" iso/EFI/BOOT/; cp "$R/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed" iso/EFI/BOOT/grubx64.efi
truncate -s 8M efi.img; mkfs.vfat efi.img >/dev/null; mmd -i efi.img ::/EFI ::/EFI/BOOT; mcopy -i efi.img iso/EFI/BOOT/* ::/EFI/BOOT/
grub-mkimage -O i386-pc-eltorito -o iso/boot/grub/bios.img -p /boot/grub biosdisk iso9660 part_gpt part_msdos normal linux search configfile echo all_video halt; cp -r /usr/lib/grub/i386-pc iso/boot/grub/
xorriso -as mkisofs -quiet -r -V CRANBERRY -iso-level 3 -o "$ISO" --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img -partition_offset 16 --mbr-force-bootable -append_partition 2 0xef efi.img -appended_part_as_gpt -c /boot.catalog -b /boot/grub/bios.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info -eltorito-alt-boot -e '--interval:appended_partition_2:all::' -no-emul-boot iso
cd ..; sha256sum "cranberry-os-$W.iso" > "cranberry-os-$W.iso.sha256"; ls -lh "$ISO"

#!/bin/bash
# wnętrze systemu (uruchamiane w chroot)
set -e
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
echo '#!/bin/sh
exit 101' > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
cat > /etc/apt/sources.list <<X
deb http://archive.ubuntu.com/ubuntu noble main restricted universe
deb http://archive.ubuntu.com/ubuntu noble-updates main restricted universe
deb http://security.ubuntu.com/ubuntu noble-security main restricted universe
X
apt-get update -q; apt-get -y -q dist-upgrade
I="apt-get install -y -q --no-install-recommends"
$I linux-image-generic initramfs-tools linux-firmware wireless-regdb zstd systemd-sysv systemd-resolved systemd-timesyncd dbus dbus-user-session polkitd libpam-systemd udev kmod locales tzdata console-setup kbd \
  network-manager wpasupplicant iproute2 iputils-ping openssh-server avahi-daemon libnss-mdns sudo nano less curl ca-certificates git unzip htop usbutils pciutils whiptail \
  casper squashfs-tools parted dosfstools e2fsprogs gdisk grub2-common grub-pc-bin grub-efi-amd64-bin grub-efi-amd64-signed shim-signed efibootmgr gnu-efi x11-utils os-prober- \
  python3 python3-venv python3-dev python3-pip gcc g++ libc6-dev make libffi-dev pkg-config \
  libopenjp2-7 libsodium23 libjpeg-turbo8 zlib1g libcurl4t64 packagekit- nginx-light ustreamer v4l-utils \
  xserver-xorg-core xserver-xorg-input-libinput xserver-xorg-legacy xserver-xorg-video-fbdev xserver-xorg-video-intel- xinit x11-xserver-utils xinput openbox \
  libgirepository1.0-dev libcairo2-dev gir1.2-gtk-3.0 gir1.2-nm-1.0 librsvg2-common libmpv2 fonts-noto-core fonts-dejavu-core libgl1-mesa-dri libinput-tools-
sed -i 's/^# *\(pl_PL.UTF-8\)/\1/;s/^# *\(en_US.UTF-8\)/\1/' /etc/locale.gen; locale-gen
echo 'LANG=pl_PL.UTF-8' > /etc/default/locale
ln -sf /usr/share/zoneinfo/Europe/Warsaw /etc/localtime; echo Europe/Warsaw > /etc/timezone
printf 'XKBMODEL="pc105"\nXKBLAYOUT="pl"\nXKBVARIANT=""\nXKBOPTIONS=""\n' > /etc/default/keyboard
printf 'ACTIVE_CONSOLES="/dev/tty[1-6]"\nCHARMAP="UTF-8"\nCODESET="Lat2"\nFONTFACE="Terminus"\nFONTSIZE="16"\n' > /etc/default/console-setup
useradd -m -u 1000 -s /bin/bash -G sudo,dialout,tty,video,render,input,audio,netdev,plugdev drukarka
passwd -l root; passwd -l drukarka
sed -i 's/^MODULES=.*/MODULES=most/' /etc/initramfs-tools/initramfs.conf; update-initramfs -u

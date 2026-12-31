#!/bin/bash
# Buduje Klippera, który udaje płytę (tryb bez drukarki).
set -e; T=$(mktemp -d); cp -r /home/drukarka/klipper "$T/k"; cd "$T/k"
printf 'CONFIG_LOW_LEVEL_OPTIONS=y\nCONFIG_MACH_LINUX=y\n' > .config; make olddefconfig >/dev/null; make -j"$(nproc)" >/dev/null
strip -o klipper-mcu out/klipper.elf; install -D -m 755 klipper-mcu /usr/local/share/drukarka/klipper-mcu; cd /; rm -rf "$T"

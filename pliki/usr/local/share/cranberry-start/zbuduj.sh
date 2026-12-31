#!/bin/bash
# Kompiluje program startowy i ekran ładowania na tym komputerze.
set -e; cd "$(dirname "$0")"; CEL=/usr/local/lib/cranberry; mkdir -p $CEL; T=$(mktemp -d)
gcc -O2 -Wall -o "$T/ekran-startowy" ekran-startowy.c
if [ "$(uname -m)" = x86_64 ] && [ -e /usr/lib/crt0-efi-x86_64.o ]; then
  gcc -O2 -Wall -Wno-pointer-sign -I/usr/include/efi -I/usr/include/efi/x86_64 -fpic -ffreestanding -fno-stack-protector -fno-stack-check -fshort-wchar -mno-red-zone -maccumulate-outgoing-args -c start.c -o "$T/start.o"
  ld -shared -Bsymbolic -nostdlib -znocombreloc -L/usr/lib -T /usr/lib/elf_x86_64_efi.lds /usr/lib/crt0-efi-x86_64.o "$T/start.o" -o "$T/start.so" -lefi -lgnuefi
  objcopy -j .text -j .sdata -j .data -j .dynamic -j .dynsym -j .rel -j .rela -j '.rel.*' -j '.rela.*' -j .reloc -j .rodata --target=efi-app-x86_64 --subsystem=10 "$T/start.so" "$T/start.efi"
fi
for f in ekran-startowy start.efi; do if [ -e "$T/$f" ]; then install -m 755 "$T/$f" $CEL/.nowy; mv -f $CEL/.nowy "$CEL/$f"; fi; done

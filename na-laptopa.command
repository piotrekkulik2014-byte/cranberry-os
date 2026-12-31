#!/bin/bash
# Instaluje tę wersję na komputerze z Cranberry OS przez Wi-Fi. Można podać adres: bash na-laptopa.command 192.168.0.50
cd "$(dirname "$0")"; ADRES="${1:-cranberry.local}"; S="/tmp/cranberry-$$"
O=(-o ControlMaster=auto -o ControlPath="$S" -o ControlPersist=60 -o ConnectTimeout=15)
F="cranberry-$(cat WERSJA)-$(date +%s)"
echo "Łączę z $ADRES. Podaj hasło do SSH (podczas pisania nic nie widać)."
if ! COPYFILE_DISABLE=1 tar czf - WERSJA aktualizuj.sh budowa pliki | ssh "${O[@]}" "drukarka@$ADRES" "mkdir -p ~/$F && tar xzf - -C ~/$F"; then
  echo; echo "Nie udało się połączyć. Sprawdź, czy laptop jest włączony i w tej samej sieci."; echo "Adres IP jest na laptopie w ustawieniach sieci. Podaj go tak:  bash na-laptopa.command 192.168.0.50"; exit 1
fi
echo "Pliki są na laptopie. Jeśli zapyta o hasło sudo, podaj to samo. Od tej wersji to ostatni raz."
ssh -t "${O[@]}" "drukarka@$ADRES" "sudo bash ~/$F/aktualizuj.sh"; W=$?
ssh -O exit "${O[@]}" "drukarka@$ADRES" 2>/dev/null
[ $W = 0 ] && echo "Uruchom laptopa ponownie dwa razy: za pierwszym przygotuje się szybki start, za drugim już zadziała."
exit $W

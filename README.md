# Cranberry OS

Mały Linux, który zamienia stary komputer w ekran drukarki 3D. Po włączeniu od razu pokazuje Klippera: bez logowania i pulpitu.

## Szybki start

**Pobierz:** [najnowsze wydanie](https://github.com/piotrekkulik2014-byte/cranberry-os/releases/latest), plik `cranberry-os-….iso`

Potrzebujesz 64-bitowego komputera, 2 GB RAM-u, 12 GB dysku i pendrive'a 4 GB.

1. Nagraj plik ISO na pendrive'a programem [balenaEtcher](https://etcher.balena.io).
2. Włącz komputer z pendrive'a i wybierz **Try without installing**.
3. Działa? Uruchom jeszcze raz i wybierz **Install Cranberry OS**. **To kasuje cały wybrany dysk** i zaczyna się dopiero po wpisaniu `ERASE`.
4. Dodaj drukarkę: podłącz płytę przez USB albo wejdź w **Ustawienia → Drukarki → Szukaj**.
5. Drukuj z zakładki **Klipper** albo z innego komputera pod adresem `http://cranberry.local`.

| Chcę | Gdzie |
|---|---|
| Internet, YouTube, OrcaSlicera | Ustawienia → Dodatki |
| te same profile Orki co na komputerze | Ustawienia → Dodatki → [Orca Sync](https://github.com/piotrekkulik2014-byte/orca-sync) |
| obraz z kamery drukarki | Ustawienia → Dodatki → Zakładka Kamera |
| zamknąć aplikację i zwolnić pamięć | przytrzymaj jej zakładkę |
| język i motyw | Ustawienia → Motyw i język |
| aktualizację | Ustawienia → System |

![Ekran Klippera](obrazki/klipper.png)

## Po co to powstało

Żeby stary laptop albo komputer mógł sterować drukarką bez grzebania w Linuksie. Klipper zwykle wymaga ręcznej instalacji kilku programów. Tutaj wszystko jest gotowe zaraz po włączeniu.

## Co potrafi

- uruchamia się prosto w ekran Klippera (KlipperScreen), po polsku albo angielsku
- steruje płytą podłączoną przez USB i drukarkami w sieci, przez Moonrakera
- sam znajduje drukarki w sieci i pilnuje, żeby po zmianie adresu IP dalej działały
- ma stronę drukarki (Mainsail) pod adresem `http://cranberry.local`
- ma dodatki: przeglądarkę, OrcaSlicera, kamerę, menedżer procesów i narzędzia programisty
- przyjmuje dyski USB na pliki do druku
- sam sprawdza i naprawia typowe usterki, bez przerywania wydruku
- aktualizuje się tylko po Twojej zgodzie i umie wrócić do poprzedniej wersji

![Ustawienia](obrazki/ustawienia.png)

![Przeglądarka](obrazki/internet.png)

## Polecenia

Połącz się przez `ssh drukarka@cranberry.local` i wpisz `drukarka`, a zobaczysz całą listę.

| Polecenie | Co robi |
|---|---|
| `drukarka stan` | co działa, adres, temperatura |
| `drukarka plyta` | szuka płyty na USB |
| `drukarka przegladarka wlacz` | dodaje zakładkę Internet |
| `drukarka cicho wlacz` | mniej hałasu i ciepła |
| `drukarka raport` | zbiera błędy do jednego pliku |

## Drukarka w sieci

Ustawienia → Drukarki → Szukaj. Każda dodana drukarka dostaje na tym komputerze stały port, na przykład `cranberry.local:7126`. Ten adres wpisz w OrcaSlicerze na innym komputerze (typ hosta: Klipper), a nie zmieni się nawet wtedy, gdy router nada drukarce nowy.

Tak działa na przykład Ender-3 V3 SE z padem Nebula, na którym jest włączony Moonraker. Po USB ta drukarka z fabrycznym oprogramowaniem Nebuli nie odpowie, bo rozmawia przez złącze ekranu.

## Cranberry Start

Na komputerach z UEFI płyta główna uruchamia mały program `start.efi` ([kod](pliki/usr/local/share/cranberry-start/start.c)), który pokazuje logo i od razu wczytuje Linuksa. Włącza się dopiero wtedy, gdy raz udowodni, że działa na danym komputerze. Po dwóch nieudanych startach albo po wciśnięciu klawisza rusza zapasowy GRUB. Komputery z BIOS-em albo włączonym Secure Boot używają ukrytego GRUB-a.

Pomiar w komputerze wirtualnym, mediana z 5 startów, od uruchomienia programu przez płytę główną:

| | GRUB | Cranberry Start |
|---|---|---|
| do startu jądra Linuksa | 11,6 s | 1,4 s |
| do startu systemu | 15,9 s | 4,9 s |

Komputer wirtualny liczy dużo wolniej niż prawdziwy, więc na zwykłym sprzęcie oba czasy są krótsze, a różnica mniejsza.

## Budowanie

Na Ubuntu 24.04, z 12 GB wolnego miejsca:

```bash
sudo ./zbuduj.sh
```

| Folder | Co w nim jest |
|---|---|
| `pliki/` | wszystko, co trafia do systemu |
| `pliki-startowe/` | ustawienia tylko dla nowej instalacji |
| `budowa/` | kolejne kroki budowania i wersje składników |
| `pamiec/` | gotowa baza z poprzedniej budowy, dzięki niej następna trwa krótko |

Działający system zaktualizujesz bez ISO: skopiuj na niego ten folder i uruchom `sudo bash aktualizuj.sh`.

## Bezpieczeństwo

- Nie zostawiaj drukującej drukarki bez opieki.
- `sudo` nie pyta o hasło, więc hasło SSH chroni cały komputer. Ustaw dobre. Przeglądarka i OrcaSlicer działają bez dostępu do `sudo`.
- Każdy w Twojej sieci domowej może otworzyć stronę drukarki. Nie wystawiaj jej do internetu.
- To wczesna wersja. Sprawdzona na jednym laptopie i na komputerze wirtualnym.

## Z czego się składa

[Klipper](https://github.com/Klipper3d/klipper), [Moonraker](https://github.com/Arksine/moonraker), [KlipperScreen](https://github.com/KlipperScreen/KlipperScreen), [Mainsail](https://github.com/mainsail-crew/mainsail) i pakiety Ubuntu 24.04 LTS. Logo to ikona z [Noto Emoji](https://github.com/googlefonts/noto-emoji) (Google, Apache 2.0) w zmienionych kolorach, a ikony w przeglądarce pochodzą z [Tabler Icons](https://tabler.io/icons) (MIT). Każdy składnik ma swoich autorów i swoją licencję. Cranberry OS nie jest z nimi oficjalnie związany.

Własny kod Cranberry OS jest na licencji [GPL-3.0](LICENSE). Powstał z pomocą Claude.

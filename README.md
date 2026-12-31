# Cranberry OS

Mały Linux, który zamienia stary komputer w ekran drukarki 3D. Po włączeniu od razu pokazuje Klippera: bez logowania, pulpitu i okienek.

![Ekran Klippera](obrazki/klipper.png)

## Co potrafi

- uruchamia się prosto w ekran Klippera (KlipperScreen), po polsku
- steruje płytą podłączoną przez USB albo drukarką w sieci, przez Moonrakera
- sam rozpoznaje płytę z Klipperem po wpięciu kabla USB, a bez drukarki też działa
- ma stronę drukarki (Mainsail) pod adresem `http://cranberry.local`
- ma opcjonalną, małą przeglądarkę z kartami, ulubionymi i filmami
- ma tryb cichy dla laptopów, które się grzeją
- nigdy nie aktualizuje się sam

![Przeglądarka](obrazki/internet.png)

## Instalacja

Potrzebujesz 64-bitowego komputera, 2 GB RAM-u, 12 GB dysku i pendrive'a 4 GB.

1. Pobierz plik ISO z zakładki **Releases**.
2. Nagraj go na pendrive'a: balenaEtcher albo Rufus w trybie DD.
3. Uruchom komputer z pendrive'a i wybierz „Wyprobuj bez instalowania”.
4. Działa? Uruchom jeszcze raz i wybierz instalację.

**Instalacja kasuje cały wybrany dysk.** Zaczyna się dopiero po wpisaniu `KASUJ`.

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

W pliku `KlipperScreen.conf` dopisz na początku:

```ini
[printer Moja drukarka]
moonraker_host: 192.168.0.50
moonraker_port: 7125
```

Tak działa na przykład Ender-3 V3 SE z padem Nebula, na którym jest włączony Moonraker. Po USB ta drukarka z fabrycznym oprogramowaniem Nebuli nie odpowie, bo rozmawia przez złącze ekranu.

## Budowanie

Na Ubuntu 24.04, z 10 GB wolnego miejsca:

```bash
sudo ./zbuduj.sh
```

| Folder | Co w nim jest |
|---|---|
| `pliki/` | wszystko, co trafia do systemu |
| `pliki-startowe/` | ustawienia tylko dla nowej instalacji |
| `budowa/` | kolejne kroki budowania i wersje składników |

Działający system zaktualizujesz bez ISO: skopiuj na niego ten folder i uruchom `sudo bash aktualizuj.sh`.

## Bezpieczeństwo

- Nie zostawiaj drukującej drukarki bez opieki.
- Każdy w Twojej sieci domowej może otworzyć stronę drukarki. Nie wystawiaj jej do internetu.
- To wczesna wersja. Sprawdzona na jednym laptopie i na komputerze wirtualnym.

## Z czego się składa

[Klipper](https://github.com/Klipper3d/klipper), [Moonraker](https://github.com/Arksine/moonraker), [KlipperScreen](https://github.com/KlipperScreen/KlipperScreen), [Mainsail](https://github.com/mainsail-crew/mainsail) i pakiety Ubuntu 24.04 LTS. Każdy z nich ma swoich autorów i swoją licencję. Cranberry OS nie jest z nimi oficjalnie związany.

Własny kod Cranberry OS jest na licencji [GPL-3.0](LICENSE). Powstał z pomocą Claude.

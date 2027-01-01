# Zmiany

## 1.3
- górny pasek pokazuje postęp druku i czas do końca, na każdej zakładce
- wiadomość, gdy druk się skończy, stanie albo przerwie go błąd; zostaje do dotknięcia
- nowa zakładka Kamera: obraz z kamery drukarki, który sam wraca po zerwaniu; poza zakładką nic nie pobiera
- przytrzymanie zakładki (albo prawy przycisk myszy) pokazuje, ile pamięci zajmuje aplikacja, i pozwala ją zamknąć

## 1.2.2
- menedżer procesów rysuje tylko to, co się zmieniło, a gdy jest na innej zakładce, nic nie liczy
- lista procesów zaczyna się od góry, także po zmianie kolejności
- obok pamięci widać, ile zajmuje sam obraz (karty AMD)

## 1.2.1
- małe okienka mają tytuł i krzyżyk, i otwierają się na środku ekranu
- OrcaSlicer bez własnych przycisków okna, od razu w języku i motywie systemu
- drukarki i filamenty włączone w Orce na innym komputerze włączają się też tutaj (Orca Sync)
- Orca Sync na Cranberry OS tylko odbiera profile; wysyłanie na inne komputery wymaga dwóch zgód albo pliku ZIP
- ostrzeżenia na ekranie Klippera znikają po 20 sekundach, błędy zostają do zamknięcia
- przy włączaniu i wyłączaniu nie widać już napisów o sprawdzaniu dysku
- menedżer procesów: prawdziwe nazwy procesów, numer PID i aplikacja, do której proces należy

## 1.2
- Cranberry Start: własny program startowy zamiast GRUB-a (komputery z UEFI, bez Secure Boot), ekran ładowania i krótszy start
- wyłączone zbędne części Linuksa; lista jest w `budowa/wylaczone.txt`, a po usunięciu z niej wiersza następna aktualizacja włącza daną część z powrotem
- prostszy instalator po angielsku, system po polsku albo angielsku
- nowe Ustawienia: drukarki, sieć, ekran i dźwięk, motywy, urządzenia, dodatki, dostęp zdalny, system
- drukarki w sieci: wyszukiwanie, stały adres `cranberry.local:7126` i samodzielne odnajdywanie po zmianie IP
- dodatki: OrcaSlicer, menedżer procesów, narzędzia programisty
- całe ustawienia Orki w jednym pliku ZIP: spakowanie i wczytanie w Dodatkach albo wysłanie z Maca i Windowsa
- wtyczka Orca Sync: kopie profili i te same profile w Orce na wszystkich komputerach
- powiadomienia o podłączonych urządzeniach, dyski USB na pliki do druku
- samodzielne wybieranie karty dźwiękowej z głośnikami
- wideo z pomocą karty graficznej
- diagnostyka i naprawa co 10 minut, podpisane aktualizacje z GitHuba z powrotem do poprzedniej wersji
- sudo bez hasła, hasło SSH zmieniane w Ustawieniach
- szybsze budowanie ISO: baza zostaje w pamięci, od nowa robi się tylko warstwa Cranberry

## 1.1
- menu Klippera działa bez podłączonej drukarki
- wykrywanie płyty po wpięciu USB
- przeglądarka: Google, karty, ulubione, pełny ekran, Dodatki
- dźwięk i filmy, panel z głośnością i jasnością, tryb cichy
- blokada stron z wirusami i dla dorosłych
- poprawiony opis hasła w instalatorze

## 1.0
- pierwsza wersja: start prosto w Klippera, instalator, SSH

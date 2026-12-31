#!/bin/bash
# Wysyła Cranberry OS na Twojego GitHuba. Nowy numer w pliku WERSJA oznacza nowe wydanie: ISO buduje GitHub,
# a małą aktualizację dla działających komputerów podpisuje ten Mac.
set -e
cd "$(dirname "$0")"
NAZWA="cranberry-os"; W="$(cat WERSJA)"; KLUCZ="$HOME/.ssh/cranberry_podpis"
if ! command -v gh >/dev/null 2>&1; then echo "Brakuje gh. Zainstaluj: brew install gh"; exit 1; fi
gh auth status >/dev/null 2>&1 || gh auth login --web --git-protocol https --scopes workflow
gh auth status 2>&1 | grep -q workflow || gh auth refresh -h github.com -s workflow
gh auth setup-git >/dev/null 2>&1 || true
JA="$(gh api user -q .login)"; ID="$(gh api user -q .id)"; REPO="$JA/$NAZWA"
[ -d .git ] || git init -q -b main
# adres bez prawdziwego maila i nazwy komputera
git config user.name "$JA"; git config user.email "$ID+$JA@users.noreply.github.com"
if gh repo view "$REPO" >/dev/null 2>&1; then
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$REPO.git"
  git fetch -q origin
  if git rev-parse -q --verify origin/main >/dev/null; then git reset -q --soft origin/main; fi
else
  gh repo create "$REPO" --public --description "Mały Linux, który od razu uruchamia Klippera na ekranie" >/dev/null
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$REPO.git"
fi

# --- klucz do podpisywania aktualizacji: powstaje raz i nigdy nie opuszcza tego Maca ---
STARY="$(git show origin/main:pliki/etc/drukarka/podpis.pub 2>/dev/null || true)"
if [ ! -f "$KLUCZ" ]; then
  if [ -n "$STARY" ]; then echo "Na GitHubie jest już klucz, ale na tym Macu go nie ma ($KLUCZ)."; echo "Przywróć plik klucza z kopii. Bez niego zainstalowane systemy nie przyjmą aktualizacji."; exit 1; fi
  mkdir -p "$HOME/.ssh"; ssh-keygen -q -t ed25519 -N "" -C cranberry -f "$KLUCZ"
  echo "Utworzyłem klucz do podpisywania: $KLUCZ. Zrób jego kopię i nikomu go nie dawaj."
fi
PUB="cranberry namespaces=\"cranberry\" $(cut -d' ' -f1,2 "$KLUCZ.pub")"
if [ -n "$STARY" ] && [ "$STARY" != "$PUB" ]; then echo "Klucz na tym Macu jest inny niż na GitHubie. Nic nie wysłałem."; exit 1; fi
printf '%s\n' "$PUB" > pliki/etc/drukarka/podpis.pub; printf '%s\n' "$REPO" > pliki/etc/drukarka/repo

git add -A
if git diff --cached --name-only | grep -qE '(^|/)(id_|cranberry_podpis|.*\.pem$)'; then echo "W folderze jest plik wyglądający na prywatny klucz. Nic nie wysłałem."; exit 1; fi
git diff --cached --quiet || git commit -q -m "${1:-Cranberry OS $W}"
git push -q -u origin main
if git ls-remote --exit-code --tags origin "v$W" >/dev/null 2>&1; then echo "Wydanie v$W już istnieje, wysłałem tylko zmiany w kodzie."; echo "Gotowe: https://github.com/$REPO"; exit; fi

# --- podpisana aktualizacja ---
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; A="$T/cranberry-aktualizacja.tar.gz"
COPYFILE_DISABLE=1 tar czf "$A" WERSJA aktualizuj.sh budowa pliki
ssh-keygen -q -Y sign -f "$KLUCZ" -n cranberry "$A"; cp WERSJA "$T/WERSJA"
git tag -f "v$W" >/dev/null; git push -q origin "v$W"
gh release view "v$W" >/dev/null 2>&1 || gh release create "v$W" --verify-tag --title "Cranberry OS $W" --notes-file ZMIANY.md >/dev/null
gh release upload "v$W" "$A" "$A.sig" "$T/WERSJA" --clobber
echo "Aktualizacja jest gotowa. GitHub buduje teraz ISO: https://github.com/$REPO/actions"
echo "Gotowe: https://github.com/$REPO"

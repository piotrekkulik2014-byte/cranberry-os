#!/bin/bash
# Wysyła Cranberry OS na Twojego GitHuba. Nowy numer w pliku WERSJA oznacza też nowe wydanie z ISO.
set -e
cd "$(dirname "$0")"
NAZWA="cranberry-os"; W="$(cat WERSJA)"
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
git add -A
git diff --cached --quiet || git commit -q -m "${1:-Cranberry OS $W}"
git push -q -u origin main
if git ls-remote --exit-code --tags origin "v$W" >/dev/null 2>&1; then
  echo "Wydanie v$W już istnieje, wysłałem tylko zmiany."
else
  git tag -f "v$W" >/dev/null; git push -q origin "v$W"
  echo "GitHub buduje teraz ISO. Potrwa to około pół godziny, postęp:"
  echo "https://github.com/$REPO/actions"
fi
echo "Gotowe: https://github.com/$REPO"

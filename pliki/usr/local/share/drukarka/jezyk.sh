# t "English" "Polski": komunikat w wybranym języku
JEZYK=$(cat /etc/drukarka/jezyk 2>/dev/null); t(){ if [ "$JEZYK" = en ]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi; }

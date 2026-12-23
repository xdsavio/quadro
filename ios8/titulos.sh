#!/bin/sh
# Quadro — títulos de PDFs locais. Executado por launchd como mobile.
export PATH=/bin:/usr/bin:/usr/sbin:/sbin LC_ALL=C
umask 077
dir=/var/mobile/Media/Estante
[ ! -L "$dir" ] && [ ! -L "$dir/Inbox" ] && cd "$dir" || exit 1
answer() {
    tmp="reply.$nonce.tmp"
    ( set -C; printf '%s\n' "$1" > "$tmp" ) && mv "$tmp" "reply.$nonce"
}
process() {
    # Um pedido contém quatro campos hexadecimais, nunca SQL nem caminhos.
    [ -f "$1" ] && [ ! -L "$1" ] && [ "$(stat -c %s "$1")" -le 4096 ] || return
    IFS=: read -r nonce asset original updated < "$1" || return
    case "$nonce$asset$original$updated" in *[!0-9A-F]*) return;; esac
    [ "${#nonce}" -eq 32 ] && [ "${#asset}" -eq 32 ] || return
    [ "$1" = "Inbox/$nonce" ] || return
    [ "${#updated}" -gt 0 ] && [ "${#updated}" -le 1160 ] && [ $((${#updated} % 2)) -eq 0 ] || return
    [ "${#original}" -gt 0 ] && [ $((${#original} % 2)) -eq 0 ] || return
    set -- /var/mobile/Containers/Data/Application/*/Documents/BKLibrary_database/iBooks_v10252011_2152.sqlite
    if [ "$#" -ne 1 ] || [ ! -f "$1" ] || [ -L "$1" ]; then answer unavailable; return; fi
    if ps -A -o comm | grep -q '/iBooks.app/iBooks$'; then answer busy; return; fi
    result=$(sqlite3 -batch -bail "$1" "
        PRAGMA busy_timeout=1500;
        BEGIN IMMEDIATE;
        UPDATE ZBKBOOKINFO SET
           ZBOOKTITLE=CAST(X'$updated' AS TEXT),
           ZSORTTITLE=CAST(X'$updated' AS TEXT),
           Z_OPT=Z_OPT+1
        WHERE ZCONTENTTYPE=2 AND ZBOOKUNIQUEID='$asset'
          AND ZDATABASEKEY='$asset'
          AND ZASSETURL LIKE 'file:///var/mobile/Media/Books/Purchases/%'
          AND hex(ZBOOKTITLE)='$original'
          AND (SELECT count(*) FROM ZBKBOOKINFO WHERE ZBOOKUNIQUEID='$asset')=1;
        SELECT CASE
            WHEN NOT EXISTS (SELECT 1 FROM ZBKBOOKINFO
                             WHERE ZBOOKUNIQUEID='$asset' OR ZDATABASEKEY='$asset') THEN 'pending'
            WHEN (SELECT count(*) FROM ZBKBOOKINFO WHERE ZBOOKUNIQUEID='$asset')=1
              AND EXISTS (SELECT 1 FROM ZBKBOOKINFO
                          WHERE ZCONTENTTYPE=2 AND ZBOOKUNIQUEID='$asset' AND ZDATABASEKEY='$asset'
                            AND ZASSETURL LIKE 'file:///var/mobile/Media/Books/Purchases/%'
                            AND hex(ZBOOKTITLE)='$updated' AND hex(ZSORTTITLE)='$updated') THEN 'ok'
            ELSE 'conflict' END;
        COMMIT;") || { answer error; return; }
    case "$(printf '%s\n' "$result" | tail -n 1)" in
        ok) answer ok;;
        pending) answer pending;;
        *) answer conflict;;
    esac
}
for req in Inbox/*; do
    case "$req" in Inbox/*[!0-9A-F]*) continue;; esac
    [ -f "$req" ] && [ ! -L "$req" ] || continue
    process "$req"
    rm -f "$req"
done
exit 0

#!/bin/sh
unset CDPATH
cd -P "$(/usr/bin/dirname "$0")" || exit 1
if [ "$#" -ne 0 ] || [ ! -x /usr/bin/python3 ] || [ ! -x /usr/bin/swift ] || [ ! -f scripts/mac_projects.py ]; then
    echo "Avvio impossibile. Consulta GUIDA-MAC.md."
    exit 1
fi
echo "AI Command Center · Apertura della finestra personale in sola lettura…"
exec /usr/bin/python3 -I -S -B scripts/mac_projects.py

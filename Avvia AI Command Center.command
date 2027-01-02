#!/bin/sh
# Finder starts this file in Terminal. Resolve the checkout even from another folder.
unset CDPATH
cd -P "$(/usr/bin/dirname "$0")" || exit 1
if [ ! -x /usr/bin/python3 ] || [ ! -f scripts/mac_demo.py ]; then
    echo "Avvio impossibile. Verifica Python 3 e la cartella AI-Command-Center."
    exit 1
fi
exec /usr/bin/python3 -I -S -B scripts/mac_demo.py "$@"

#!/usr/bin/env bash
# Sube la colección importada en el PC (base de datos y fotos) a la Raspberry Pi. Se usa una vez, al instalar.
# Uso desde el PC, en Git Bash, en la carpeta del proyecto:
#   deploy/subir_datos.sh daviduser@<ip-o-nombre-de-la-pi>
# No pisa una base que ya exista en la Pi (para no perder lo que hayas cambiado allí), salvo con --forzar.
set -euo pipefail

cd "$(dirname "$0")/.."
DESTINO="${1:?Indica la Pi: deploy/subir_datos.sh daviduser@raspberry}"
FORZAR="${2:-}"
REMOTO="projects/monedillas/data"
PY=venv/Scripts/python
[ -x "$PY" ] || PY=venv/bin/python

if ssh "$DESTINO" "test -e $REMOTO/monedas.db" && [ "$FORZAR" != "--forzar" ]; then
    echo "En la Pi ya hay una base en ~/$REMOTO/monedas.db: no la piso. Si de verdad quieres reemplazarla: $0 $DESTINO --forzar" >&2
    exit 1
fi

# Copia coherente de la base (incluye lo que aún esté en el fichero -wal)
TEMPORAL="$(mktemp -d)"
trap 'rm -rf "$TEMPORAL"' EXIT
"$PY" - data/monedas.db "$TEMPORAL/monedas.db" <<'PY'
import sqlite3, sys
origen, copia = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
with copia:
    origen.backup(copia)
n = copia.execute("SELECT COUNT(*) FROM monedas").fetchone()[0]
print(f"Base lista para subir: {n} monedas")
PY

ssh "$DESTINO" "mkdir -p $REMOTO/imagenes"
echo "==> Subiendo la base"
scp -q "$TEMPORAL/monedas.db" "$DESTINO:$REMOTO/monedas.db"
echo "==> Subiendo las fotos ($(ls data/imagenes | wc -l) ficheros, unos $(du -sh data/imagenes | cut -f1))"
tar -C data -cf - imagenes | ssh "$DESTINO" "tar -C $REMOTO -xf -"
echo "Hecho. En la Pi: sudo systemctl restart monedillas-api"

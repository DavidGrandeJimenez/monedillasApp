#!/usr/bin/env bash
# Copia de seguridad diaria, con la API en marcha.
# - La base de datos: una copia por día (sqlite3 backup, seguro con WAL), comprimida; se borran las de más de 30 días.
# - Las fotos: se copian a una carpeta espejo solo las nuevas. Su nombre es la huella de la foto y nunca cambia,
#   así que no hace falta una copia por día (serían ~90 MB diarios).
# Pon BACKUP_DIR en otro disco o carpeta sincronizada: si la tarjeta SD muere, la copia tiene que sobrevivir.
set -euo pipefail

cd "$(dirname "$0")/.."
BD="${MONEDAS_DB:-data/monedas.db}"
FOTOS="${MONEDAS_IMAGENES:-data/imagenes}"
DESTINO="${BACKUP_DIR:-$HOME/backups/monedillas}"
mkdir -p "$DESTINO/imagenes"

ARCHIVO="$DESTINO/monedas-$(date +%F).db"
venv/bin/python - "$BD" "$ARCHIVO" <<'PY'
import sqlite3, sys
origen = sqlite3.connect(sys.argv[1])
copia = sqlite3.connect(sys.argv[2])
with copia:
    origen.backup(copia)
copia.close()
origen.close()
PY
gzip -f "$ARCHIVO"
find "$DESTINO" -maxdepth 1 -name 'monedas-*.db.gz' -mtime +30 -delete

NUEVAS=$(cp -rnv "$FOTOS/." "$DESTINO/imagenes/" | wc -l)
echo "Copia guardada en $ARCHIVO.gz y $NUEVAS fotos nuevas en $DESTINO/imagenes"

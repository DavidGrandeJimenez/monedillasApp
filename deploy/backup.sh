#!/usr/bin/env bash
# Copia de seguridad diaria, con la API en marcha.
# - Las bases de datos (monedas y Biblioteca): una copia por día (sqlite3 backup, seguro con WAL), comprimida; se borran las de más de 30 días.
# - Las fotos: se copian a una carpeta espejo solo las nuevas. Su nombre es la huella de la foto y nunca cambia,
#   así que no hace falta una copia por día (serían ~90 MB diarios).
# Pon BACKUP_DIR en otro disco o carpeta sincronizada: si la tarjeta SD muere, la copia tiene que sobrevivir.
# - Fuera de la Pi: si en el .env está RCLONE_DESTINO (por ejemplo «gdrive:monedillas»), se sube la carpeta de copias
#   a Google Drive con rclone. Solo se suben los ficheros nuevos; las bases de más de 90 días se borran también allí.
#   Si la subida falla, avisa por Telegram (notificar.sh) y el servicio termina con error.
set -euo pipefail

cd "$(dirname "$0")/.."
FOTOS="${MONEDAS_IMAGENES:-data/imagenes}"
DESTINO="${BACKUP_DIR:-$HOME/backups/monedillas}"
mkdir -p "$DESTINO/imagenes"

# copiar <base> <prefijo>: una copia comprimida por día de cada base (monedas y Biblioteca)
copiar() {
    [ -f "$1" ] || return 0
    local archivo="$DESTINO/$2-$(date +%F).db"
    venv/bin/python - "$1" "$archivo" <<'PY'
import sqlite3, sys
origen = sqlite3.connect(sys.argv[1])
copia = sqlite3.connect(sys.argv[2])
with copia:
    origen.backup(copia)
copia.close()
origen.close()
PY
    gzip -f "$archivo"
    find "$DESTINO" -maxdepth 1 -name "$2-*.db.gz" -mtime +30 -delete
    echo "Copia guardada en $archivo.gz"
}

copiar "${MONEDAS_DB:-data/monedas.db}" monedas
copiar "${BIBLIOTECA_DB:-data/biblioteca.db}" biblioteca

NUEVAS=$(cp -rnv "$FOTOS/." "$DESTINO/imagenes/" | wc -l)
echo "$NUEVAS fotos nuevas en $DESTINO/imagenes"

# Copia fuera de la Pi (Google Drive u otro destino de rclone)
if [ -n "${RCLONE_DESTINO:-}" ]; then
    if ! command -v rclone >/dev/null; then
        echo "Falta rclone: instálalo o quita RCLONE_DESTINO del .env" >&2
        deploy/notificar.sh copia "rclone no está instalado en la Pi"
        exit 1
    fi
    # copy nunca borra nada en el destino: si algo se borrara aquí por error, allí sigue
    if rclone copy "$DESTINO" "$RCLONE_DESTINO" --transfers 2 --retries 5 --low-level-retries 10 --stats-one-line -v \
        && rclone delete "$RCLONE_DESTINO" --min-age 90d --include "/*.db.gz" -v; then
        echo "Copia subida a $RCLONE_DESTINO"
    else
        deploy/notificar.sh copia "rclone no ha podido subir la copia a $RCLONE_DESTINO"
        exit 1
    fi
fi

#!/usr/bin/env bash
# Envía un aviso por Telegram cuando un servicio cae.
# Uso (lo llama systemd):
#   notificar.sh caida   <servicio>   desde ExecStopPost, cada vez que se para
#   notificar.sh rendido <servicio>   desde la unidad OnFailure, cuando systemd deja de reintentar
#   notificar.sh copia   <motivo>     desde backup.sh, si la copia no se ha podido subir fuera de la Pi
# Opcional: BOT_TOKEN y ADMIN_CHAT_ID en el .env (puede ser el bot de mein-planning o de meine-finanzen). Sin ellos no avisa.

MODO="${1:-caida}"
SERVICIO="${2:-monedillas-api}"

if [ -z "$BOT_TOKEN" ] || [ -z "$ADMIN_CHAT_ID" ]; then
    echo "notificar.sh: faltan BOT_TOKEN o ADMIN_CHAT_ID" >&2
    exit 0
fi

if [ "$MODO" = "copia" ]; then
    TITULO="💾 La copia de seguridad de Monedillas no ha salido de $(hostname): $2
La copia local sí está hecha. Revísalo con: journalctl -u monedillas-backup -n 50
Si el permiso de Google ha caducado: rclone config reconnect gdrive:"
    SERVICIO="monedillas-backup"
elif [ "$MODO" = "caida" ]; then
    # Parada limpia (systemctl stop, reinicio por deploy...): no avisar
    if [ "$SERVICE_RESULT" = "success" ]; then
        exit 0
    fi
    TITULO="⚠️ $SERVICIO se ha caído en $(hostname)
Resultado: ${SERVICE_RESULT:-?} | ${EXIT_CODE:-?} ${EXIT_STATUS:-?}
systemd lo reiniciará en 10 s."
else
    TITULO="⛔ systemd ha dejado de reintentar $SERVICIO en $(hostname).
Revísalo con: journalctl -u $SERVICIO -n 100"
fi

# Si el usuario no puede leer el journal, simplemente no se adjunta
LOG="$(journalctl -u "$SERVICIO" -n 15 --no-pager -o cat 2>/dev/null | tail -c 3000)"

TEXTO="$TITULO"
if [ -n "$LOG" ]; then
    TEXTO="$TEXTO

Últimas líneas del log:
$LOG"
fi

curl -s -o /dev/null --max-time 15 \
    "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${ADMIN_CHAT_ID}" \
    --data-urlencode "text=${TEXTO}" \
    || echo "notificar.sh: no se pudo enviar el aviso" >&2

exit 0

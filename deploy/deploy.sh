#!/usr/bin/env bash
# Actualiza el código en la Raspberry Pi y reinicia la API.
# Uso desde el PC:  ssh -t daviduser@<ip-pi> ~/projects/monedillas/deploy/deploy.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> git pull"
git pull --ff-only

echo "==> Instalando dependencias"
venv/bin/python -m pip install -q -r requirements.txt

echo "==> Reiniciando la API"
sudo systemctl restart monedillas-api

sleep 3
systemctl --no-pager --lines=5 status monedillas-api
echo "==> Salud de la API"
curl -s http://127.0.0.1:8002/api/salud && echo

#!/bin/sh
set -eu

OUTPUT_DIR="${OUTPUT_DIR:-/srv/www}"
REFRESH_INTERVAL="${REFRESH_INTERVAL:-1800}"
mkdir -p "$OUTPUT_DIR"

echo "[sapmidal] Bygger første utgave..."
python3 /app/build.py || echo "[sapmidal] Advarsel: første henting feilet, prøver igjen senere."

(
  while true; do
    sleep "$REFRESH_INTERVAL"
    echo "[sapmidal] Oppdaterer nyheter..."
    python3 /app/build.py || echo "[sapmidal] Advarsel: oppdatering feilet."
  done
) &

echo "[sapmidal] Serverer $OUTPUT_DIR på port 8000"
exec python3 -m http.server 8000 --bind 0.0.0.0 --directory "$OUTPUT_DIR"

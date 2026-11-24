#!/usr/bin/env bash
# Start de Rijnland kaart-demo: statische server + simulatie + browser.
#
# Gebruik (vanuit nldt/events/simulation of via PYTHON=...):
#   ./start_kaart.sh                       # rain-scenario, 15 rondes
#   ./start_kaart.sh --scenario storm      # args gaan naar kaart_demo.py
#   PYTHON=venv/bin/python ./start_kaart.sh
#
# Vereist alleen Python-stdlib voor de demo zelf; --llm ollama vraagt
# daarnaast httpx, de webhook-modus fastapi.
set -euo pipefail
cd "$(dirname "$0")"

LIVE=0
if [ "${1:-}" = "--live" ]; then LIVE=1; shift; fi

PY="${PYTHON:-python3}"
URL="http://localhost:8888"

# Live-modus: kaart_server.py serveert de geïntegreerde simulatie zelf;
# exec vervangt dit proces, waardoor het statische-serverblok hieronder
# wordt overgeslagen.
if [ "$LIVE" = "1" ]; then
  echo "[kaart] live-server starten: $PY kaart_server.py $*"
  ( sleep 2
    if [ "${NO_OPEN:-0}" != "1" ] && command -v open >/dev/null 2>&1; then
      open "$URL"
    fi ) &
  exec "$PY" kaart_server.py "$@"
fi

if curl -sf -o /dev/null "$URL/kaart.html"; then
  echo "[kaart] server draait al op $URL"
else
  echo "[kaart] start statische server op poort 8888 ..."
  "$PY" server.py >/tmp/nldt-kaart-server.log 2>&1 &
  echo $! > /tmp/nldt-kaart-server.pid
  for _ in $(seq 1 20); do
    curl -sf -o /dev/null "$URL/" && break
    sleep 0.3
  done
  echo "[kaart] server gestart (pid $(cat /tmp/nldt-kaart-server.pid), log /tmp/nldt-kaart-server.log)"
fi

echo "[kaart] simulatie starten: $PY kaart_demo.py $*"
"$PY" kaart_demo.py "$@"

if [ "${NO_OPEN:-0}" != "1" ] && command -v open >/dev/null 2>&1; then
  open "$URL/kaart.html"
fi
echo "[kaart] klaar — open $URL/kaart.html als de browser niet vanzelf ging"

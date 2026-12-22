#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"

echo "Starte lokales Docker-Projekt \"intranet\" unter http://127.0.0.1:8000/intranet ..."
docker compose up --build -d

echo ""
echo "Läuft lokal unter: http://127.0.0.1:8000/intranet"
echo "Stoppen mit:       docker compose down"

#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
docker info >/dev/null
python3 scripts/setup_env.py
docker compose up -d --build
docker compose ps
echo "Leafmark is available at http://127.0.0.1:3000 (or WEB_PORT in .env)"

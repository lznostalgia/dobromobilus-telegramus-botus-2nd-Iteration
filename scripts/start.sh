#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

compose() {
  if docker compose version >/dev/null 2>&1; then
    docker compose "$@"
  elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose "$@"
  else
    echo "Не найден docker compose и docker-compose." >&2
    exit 1
  fi
}

python3 scripts/init_env.py

if grep -q 'PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE' .env; then
  echo "Сначала вставьте BOT_TOKEN в .env"
  exit 1
fi

if ! grep -Eq '^ADMIN_IDS=[0-9]' .env; then
  echo "Сначала укажите ADMIN_IDS в .env"
  exit 1
fi

compose up --build -d
compose ps
echo "Контейнеры запущены."

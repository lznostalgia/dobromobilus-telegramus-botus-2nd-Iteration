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

# Останавливает контейнеры, том Postgres не удаляет.
compose stop
compose ps
echo "Контейнеры остановлены. Данные Postgres сохранены."

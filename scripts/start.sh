#!/usr/bin/env sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
python3 scripts/init_env.py
docker compose up -d --build --wait
docker compose exec -T backend python manage.py seed_demo

#!/usr/bin/env bash
# Everything about the infrastructure files that can be checked without a server.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"

# Placeholders for the values infra/.env.example leaves empty.
export DOMAIN=photos.example.test ACME_EMAIL=ops@example.test POSTGRES_PASSWORD=placeholder
export STORAGE_BUCKET=placeholder STORAGE_ACCESS_KEY_ID=placeholder STORAGE_SECRET_ACCESS_KEY=placeholder

production=(docker compose --env-file infra/.env.example -f infra/docker-compose.yml --profile tools)
caddy_image=$(grep -oE 'caddy:[0-9][^ ]*' infra/docker-compose.yml)

echo "== shell scripts"
scripts=(infra/*.sh infra/tests/*.sh testing/*.sh)
for script in "${scripts[@]}"; do
  bash -n "$script"
done
if command -v shellcheck >/dev/null; then
  shellcheck "${scripts[@]}"
else
  echo "shellcheck is not installed: syntax checked only"
fi

echo "== compose files"
docker compose -f testing/docker-compose.yml config --quiet
"${production[@]}" config --quiet
"${production[@]}" config --format json | python3 -c '
import json, sys
services = json.load(sys.stdin)["services"]
published = sorted(name for name, service in services.items() if service.get("ports"))
unlogged = sorted(name for name, s in services.items() if "max-size" not in s.get("logging", {}).get("options", {}))
unlimited = sorted(name for name, service in services.items() if not service.get("mem_limit"))
assert published == ["caddy"], f"only caddy may publish ports, found {published}"
assert not unlogged, f"no log rotation: {unlogged}"
assert not unlimited, f"no memory limit: {unlimited}"
'

echo "== Caddyfile"
caddy=(docker run --rm --memory 128m -e DOMAIN -e ACME_EMAIL -v "$root/infra/caddy:/etc/caddy:ro" "$caddy_image" caddy)
"${caddy[@]}" validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 ||
  "${caddy[@]}" validate --config /etc/caddy/Caddyfile
echo "valid"
./infra/tests/caddy_logs_test.sh

echo "== deploy script"
./infra/tests/deploy_test.sh

echo "== Python helpers"
uv run --script testing/test_images.py
PYTHONPATH=infra/backup uv run --no-project --with boto3==1.44.13 python -m unittest discover -s infra/tests

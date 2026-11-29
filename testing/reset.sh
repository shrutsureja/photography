#!/usr/bin/env bash
# Delete the local database and bucket, then start them again empty. Local containers only.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"

echo "reset: deleting the local database and bucket volumes"
docker compose -f testing/docker-compose.yml down --volumes --remove-orphans
make --no-print-directory up

if [[ -f apps/api/pyproject.toml ]]; then
  make --no-print-directory migrate
else
  echo "reset: skipped migrations, apps/api is not there yet"
fi
echo "reset: done. Run 'make seed' (with 'make api' and 'make worker' running) for sample data."

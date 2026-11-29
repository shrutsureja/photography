#!/usr/bin/env bash
# The production API and worker containers on this machine, with their memory limits.
#   testing/rehearsal.sh up                      build, start empty or keep data (FACE_ENGINE=insightface for the model)
#   testing/rehearsal.sh compose <args...>       docker compose for that stack
#   testing/rehearsal.sh run <command...>        a command with the environment that points at it
#   testing/rehearsal.sh down                    remove its containers and data
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname "$here")

compose() {
  docker compose -p photo-rehearsal --env-file "$here/rehearsal.env" \
    -f "$root/infra/docker-compose.yml" -f "$here/rehearsal.override.yml" "$@"
}

run() {
  "$here/with-env.sh" env \
    API_PROXY_URL=http://localhost:8020 \
    DATABASE_URL=postgresql://photo:photo@127.0.0.1:5453/photo \
    STORAGE_ENDPOINT_URL=http://localhost:9120 \
    STORAGE_PUBLIC_ENDPOINT_URL=http://localhost:9120 \
    "$@"
}

up() {
  docker build --quiet --tag photo-rehearsal-api:latest "$root/apps/api" >/dev/null
  compose up --detach --wait db storage
  run uv run --script "$here/bucket_setup.py"
  compose run --rm migrate
  compose up --detach --wait api worker zip-worker
}

command=${1:-}
[[ $# -gt 0 ]] && shift
case $command in
  up) up ;;
  compose) compose "$@" ;;
  run) run "$@" ;;
  down) compose --profile tools down --volumes --remove-orphans ;;
  *)
    echo "usage: testing/rehearsal.sh up | compose <args> | run <command> | down" >&2
    exit 2
    ;;
esac

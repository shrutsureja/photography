#!/usr/bin/env bash
# docker compose for production: infra/compose.sh <compose command> [args...]
# Uses the env file next to this script and the image tag of the running deployment.
set -euo pipefail

infra=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

if [[ -z ${IMAGE_TAG:-} && -f $infra/.deployed ]]; then
  IMAGE_TAG=$(<"$infra/.deployed")
fi
export IMAGE_TAG=${IMAGE_TAG:-latest}

files=(-f "$infra/docker-compose.yml")
# Used by the restore test to join the local test stack's network.
if [[ -n ${COMPOSE_EXTRA_FILE:-} ]]; then
  files+=(-f "$COMPOSE_EXTRA_FILE")
fi

exec docker compose --env-file "${PHOTO_ENV_FILE:-$infra/.env}" "${files[@]}" "$@"

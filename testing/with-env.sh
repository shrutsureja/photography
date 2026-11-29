#!/usr/bin/env bash
# Run a command with the local stack's environment: testing/with-env.sh <command> [args...]
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

while IFS='=' read -r key value; do
  if [[ -z $key || $key == \#* ]]; then
    continue
  fi
  case $key in
    # Behaviour switches may come from the shell. Everything else always points at the local stack,
    # so an exported DATABASE_URL from another project can never be migrated or seeded by accident.
    FACE_ENGINE | FACE_MODEL | FACE_CONCURRENCY | LOG_LEVEL)
      if [[ -n ${!key:-} ]]; then
        continue
      fi
      ;;
  esac
  export "$key=$value"
done <"$here/local.env"

exec "$@"

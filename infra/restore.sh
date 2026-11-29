#!/usr/bin/env bash
# Restore a database dump from the bucket into a NEW database. The live one is never touched.
#   infra/restore.sh list
#   infra/restore.sh [latest|<key>] [database]      (default: latest into photo_restore)
set -euo pipefail

infra=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

if [[ ${1:-} == list ]]; then
  exec "$infra/compose.sh" run --rm -T backup list
fi

exec "$infra/compose.sh" run --rm -T backup restore "${1:-latest}" --into "${2:-photo_restore}"

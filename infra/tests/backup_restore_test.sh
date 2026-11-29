#!/usr/bin/env bash
# Dump the production database service to the local test bucket and restore it into a second
# database, using the production compose file and restore script. Needs 'make up'.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)

unset DATABASE_URL STORAGE_ENDPOINT_URL STORAGE_PUBLIC_ENDPOINT_URL STORAGE_REGION STORAGE_BUCKET
unset STORAGE_ACCESS_KEY_ID STORAGE_SECRET_ACCESS_KEY STORAGE_FORCE_PATH_STYLE POSTGRES_PASSWORD

storage=$(docker compose -f "$root/testing/docker-compose.yml" ps --quiet storage)
[[ -n $storage ]] || {
  echo "the local stack is not running; start it with 'make up'" >&2
  exit 1
}
LOCAL_NETWORK=$(docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}' "$storage")

# Its own project name, so tearing it down can never reach another deployment's data.
export COMPOSE_PROJECT_NAME=photo-restore-test
export COMPOSE_EXTRA_FILE=$root/infra/tests/restore.override.yml
export PHOTO_ENV_FILE=$work/production.env
export IMAGE_TAG=restore-test
export LOCAL_NETWORK
BACKUP_PREFIX=backups/restore-test-$(date +%s)-$$/
export BACKUP_PREFIX

# The database is addressed by container name: the local stack also has a service called db.
cat >"$PHOTO_ENV_FILE" <<ENV
DOMAIN=photos.example.test
ACME_EMAIL=ops@example.test
POSTGRES_PASSWORD=restoretestonly
DATABASE_URL=postgresql://photo:restoretestonly@$COMPOSE_PROJECT_NAME-db-1:5432/photo
STORAGE_ENDPOINT_URL=http://storage:9000
ENV
grep -E '^STORAGE_(REGION|BUCKET|ACCESS_KEY_ID|SECRET_ACCESS_KEY|FORCE_PATH_STYLE)=' \
  "$root/testing/local.env" >>"$PHOTO_ENV_FILE"

compose() { "$root/infra/compose.sh" "$@"; }
cleanup() {
  compose down --volumes >/dev/null 2>&1 || echo "could not remove the $COMPOSE_PROJECT_NAME containers" >&2
  rm -rf -- "${work:?}"
}
trap cleanup EXIT

fail() {
  echo "FAIL $*" >&2
  exit 1
}
sql() { compose exec -T db psql -U photo -d "$1" --set=ON_ERROR_STOP=1 -Atqc "$2"; }

compose build --quiet backup
compose up -d --wait db

sql photo "CREATE EXTENSION vector;
  CREATE TABLE faces (id int PRIMARY KEY, embedding halfvec(512) NOT NULL);
  INSERT INTO faces
  SELECT n, (SELECT array_agg(random())::real[]::halfvec(512) FROM generate_series(1, 512 + n * 0))
  FROM generate_series(1, 500) AS n;"
fingerprint="SELECT count(*) || ' ' || md5(string_agg(id || embedding::text, ',' ORDER BY id)) FROM faces"
before=$(sql photo "$fingerprint")

compose run --rm -T backup once
[[ $("$root/infra/restore.sh" list | grep -c '\.dump') == 1 ]] || fail "the dump is not listed"
"$root/infra/restore.sh" latest photo_restore
after=$(sql photo_restore "$fingerprint")
[[ $before == "$after" ]] || fail "restored data differs: '$before' and '$after'"
echo "ok   ${after%% *} rows with vectors restored into a second database, byte for byte"

if "$root/infra/restore.sh" latest photo_restore >/dev/null 2>&1; then
  fail "restoring over an existing database must fail"
fi
if "$root/infra/restore.sh" latest photo >/dev/null 2>&1; then
  fail "restoring over the live database must fail"
fi
[[ $(sql photo "$fingerprint") == "$before" ]] || fail "the live database changed"
echo "ok   existing databases are never overwritten"

# The swap documented in docs/architecture/deployment.md: the restored copy becomes the live one.
sql photo "DELETE FROM faces"
compose exec -T db psql -U photo -d postgres --set=ON_ERROR_STOP=1 --quiet \
  -c 'ALTER DATABASE photo RENAME TO photo_old' \
  -c 'ALTER DATABASE photo_restore RENAME TO photo'
[[ $(sql photo "$fingerprint") == "$before" ]] || fail "the swapped-in database is not the restored one"
echo "ok   the restored database can replace the live one"

# A deploy waits for every service to be healthy, the scheduler included.
compose up -d --wait --wait-timeout 60 backup || fail "the backup service did not become healthy in time"
echo "ok   the backup scheduler becomes healthy quickly enough for a deploy"

published=$(docker inspect --format '{{json .HostConfig.PortBindings}}' "$COMPOSE_PROJECT_NAME-db-1")
[[ $published == "{}" || $published == "null" ]] || fail "the production database publishes ports: $published"
echo "ok   the production database publishes no port"

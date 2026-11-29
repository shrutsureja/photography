#!/usr/bin/env bash
# Run the real Caddyfile against stand-in upstreams and prove its logs keep secrets out.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
image=$(grep -oE 'caddy:[0-9][^ ]*' "$root/infra/docker-compose.yml")
name=photo-logs-test-$$
containers=("$name-proxy" "$name-api" "$name-web")

cleanup() {
  docker rm --force "${containers[@]}" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL $*" >&2
  exit 1
}

docker network create "$name" >/dev/null
docker run -d --memory 64m --name "$name-api" --network "$name" --network-alias api "$image" \
  caddy respond --listen :8000 ok >/dev/null
docker run -d --memory 64m --name "$name-web" --network "$name" --network-alias web "$image" \
  caddy respond --listen :3000 ok >/dev/null
# A bare port as the site address: plain HTTP, no certificate.
docker run -d --memory 128m --name "$name-proxy" --network "$name" \
  -e DOMAIN=:8080 -e ACME_EMAIL=ops@example.test -v "$root/infra/caddy:/etc/caddy:ro" "$image" >/dev/null

fetch() {
  docker exec "$name-proxy" wget -q -O /dev/null --header "Cookie: session=SECRET-cookie" \
    --header "Referer: https://photos.example.test/e/SECRET-referer" "http://127.0.0.1:8080$1"
}

ready=""
for _ in $(seq 1 50); do
  if fetch /api/v1/health 2>/dev/null; then
    ready=yes
    break
  fi
  sleep 0.2
done
[[ -n $ready ]] || fail "the proxy never answered"

# The three things the compose health check and deploy.sh run inside this container.
docker exec "$name-proxy" wget -q -O /dev/null http://127.0.0.1:2019/config/ || fail "no admin endpoint"
docker exec "$name-proxy" wget -q -O /dev/null http://127.0.0.1:8081/api/v1/ready || fail "no health listener"
docker exec "$name-proxy" caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || fail "reload failed"

fetch "/api/v1/public/events/SECRET-slug/photos?X-Amz-Signature=SECRET-signature"
fetch "/e/SECRET-pageslug?phone=SECRET-query"
# With the API gone the proxy writes an error log for the same request.
docker rm --force "$name-api" >/dev/null
fetch "/api/v1/public/events/SECRET-downslug/photos?token=SECRET-downquery" 2>/dev/null &&
  fail "the request should have failed without an API"
sleep 0.5

logs=$(docker logs "$name-proxy" 2>&1)
grep -q '"logger":"http.log.access' <<<"$logs" || fail "no access log was written"
grep -q '"logger":"http.log.error' <<<"$logs" || fail "no error log was written"
grep -qF '"uri":"/api/v1/public/events//photos"' <<<"$logs" || fail "the redacted path is missing"
if grep -q 'SECRET' <<<"$logs"; then
  grep 'SECRET' <<<"$logs" >&2
  fail "secrets reached the logs"
fi
echo "ok   access and error logs carry no query strings, slugs, headers or cookies"

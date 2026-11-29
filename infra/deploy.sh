#!/usr/bin/env bash
# Deploy one commit of main on the server: infra/deploy.sh [commit]   (default: origin/main)
#
# build -> backup -> migrate -> doctor -> start -> health check. A failure before "start" leaves the running
# version untouched; a failure after it brings the previous version back. Migrations are never
# undone, so each one must also work with the code of the release before it.
set -euo pipefail

infra=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname "$infra")
state=$infra/.deployed
images=(photo-api photo-web photo-backup)
workers=(worker zip-worker)
health_attempts=${HEALTH_ATTEMPTS:-30}
health_delay=${HEALTH_DELAY:-5}

log() { echo "deploy: $*"; }
die() {
  echo "deploy: $*" >&2
  exit 1
}

compose() { "$infra/compose.sh" "$@"; }

workers_are_stable() {
  local service container restarts
  for service in "${workers[@]}"; do
    container=$(compose ps --status running -q "$service") || return 1
    [[ -n $container ]] || return 1
    restarts=$(docker inspect --format '{{.RestartCount}}' "$container") || return 1
    [[ $restarts == 0 ]] || return 1
  done
}

healthy() {
  local attempt
  for ((attempt = 1; attempt <= health_attempts; attempt++)); do
    # Through Caddy, so routing is checked together with the API, its database and its bucket.
    if compose exec -T caddy wget -q -O /dev/null http://127.0.0.1:8081/api/v1/ready; then
      sleep "$health_delay"
      if workers_are_stable; then
        return 0
      fi
    fi
    sleep "$health_delay"
  done
  return 1
}

# Chained with && because errexit is off inside a function called from a condition.
prepare() {
  log "building images" &&
    compose build &&
    log "checking the Caddyfile" &&
    compose run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile &&
    log "starting the database" &&
    compose up -d --wait db &&
    log "backing up the database" &&
    compose run --rm backup once &&
    log "applying migrations" &&
    compose run --rm migrate &&
    # Also downloads a missing face model, here and alone: the API and the worker both load it
    # at start, and two downloads into one volume would corrupt each other.
    log "checking database, bucket and face model" &&
    compose run --rm api photo doctor
}

start() {
  log "starting services" &&
    compose up -d --wait --wait-timeout 180 --remove-orphans &&
    compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile &&
    log "health check" &&
    healthy
}

remove_old_images() {
  local keep_current=$1 keep_previous=$2 image tag
  for image in "${images[@]}"; do
    for tag in $(docker image ls "$image" --format '{{.Tag}}'); do
      if [[ $tag != "$keep_current" && $tag != "$keep_previous" ]]; then
        docker image rm "$image:$tag" >/dev/null || log "could not remove old image $image:$tag"
      fi
    done
  done
  docker builder prune --force --filter until=168h >/dev/null || log "could not prune the build cache"
}

roll_back() {
  local previous=$1
  # Container logs stay on the server: this output ends up in GitHub Actions.
  compose ps || true
  if [[ -z $previous ]]; then
    die "the first release is unhealthy and there is nothing to roll back to. Inspect: infra/compose.sh logs"
  fi
  log "rolling back to $previous"
  git -C "$root" checkout --quiet --detach "$previous"
  export IMAGE_TAG=$previous
  if start; then
    die "release failed; $previous is running again. Inspect: infra/compose.sh logs"
  fi
  die "release failed and so did the rollback to $previous. The site needs manual attention"
}

release() {
  local sha=$1 previous=$2
  export IMAGE_TAG=$sha
  if ! prepare; then
    if [[ -n $previous ]]; then
      git -C "$root" checkout --quiet --detach "$previous"
    fi
    die "failed before switching versions; the running services were not replaced"
  fi
  if ! start; then
    roll_back "$previous"
  fi
  echo "$sha" >"$state"
  remove_old_images "$sha" "$previous"
  log "$sha is live"
}

main() {
  cd "$root"
  local previous="" sha
  if [[ -f $state ]]; then
    previous=$(<"$state")
  fi

  # Second pass: the target is checked out, so this is its own version of the script.
  if [[ -n ${DEPLOY_CHECKED_OUT:-} ]]; then
    release "$DEPLOY_CHECKED_OUT" "$previous"
    return
  fi

  [[ -f ${PHOTO_ENV_FILE:-$infra/.env} ]] || die "infra/.env is missing; copy infra/.env.example and fill it in"
  # Descriptor 9 survives the exec below, so the lock covers both passes.
  exec 9>"$infra/.deploy.lock"
  flock -n 9 || die "another deploy is running"

  [[ -z $(git status --porcelain --untracked-files=no) ]] || die "tracked files were changed on the server"
  git fetch --quiet origin main
  sha=$(git rev-parse --verify --quiet "${1:-origin/main}^{commit}") || die "unknown commit: ${1:-origin/main}"
  git merge-base --is-ancestor "$sha" origin/main || die "$sha is not on main"
  git checkout --quiet --detach "$sha"
  log "deploying $sha (running: ${previous:-nothing})"
  DEPLOY_CHECKED_OUT=$sha exec "$infra/deploy.sh"
}

# Everything is parsed before it runs, because the checkout rewrites this file.
main "$@"
exit

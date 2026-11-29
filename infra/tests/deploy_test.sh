#!/usr/bin/env bash
# Drive infra/deploy.sh against a throwaway repository and a fake docker, including every failure.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "${work:?}"' EXIT

export HEALTH_ATTEMPTS=2 HEALTH_DELAY=0 FAKE_LOG=$work/docker.log
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.test
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.test
unset IMAGE_TAG PHOTO_ENV_FILE COMPOSE_EXTRA_FILE DEPLOY_CHECKED_OUT

mkdir "$work/bin"
cat >"$work/bin/docker" <<'FAKE'
#!/usr/bin/env bash
# FAKE_FAIL: fail calls containing this text, only for image tag FAKE_FAIL_TAG when that is set.
echo "${IMAGE_TAG:--} $*" >>"$FAKE_LOG"
if [[ -n ${FAKE_FAIL:-} && "$*" == *"$FAKE_FAIL"* ]]; then
  if [[ -z ${FAKE_FAIL_TAG:-} || ${IMAGE_TAG:-} == "$FAKE_FAIL_TAG" ]]; then
    exit 1
  fi
fi
case "$*" in
  *"ps --status running -q "*worker) echo worker-id ;;
  inspect*) echo "${FAKE_RESTARTS:-0}" ;;
  "image ls photo-api"*) printf '%s\n' ${FAKE_TAGS:-} ;;
esac
FAKE
chmod +x "$work/bin/docker"
export PATH="$work/bin:$PATH"

git init --quiet --bare --initial-branch=main "$work/origin.git"
git clone --quiet "$work/origin.git" "$work/author" 2>/dev/null
mkdir "$work/author/infra"
cp "$root"/infra/deploy.sh "$root"/infra/compose.sh "$root"/infra/.gitignore "$work/author/infra/"
printf '.env\n' >"$work/author/.gitignore"

publish() { # publish <label> -> commit hash on main
  echo "$1" >"$work/author/version"
  git -C "$work/author" add -A
  git -C "$work/author" commit --quiet -m "$1"
  git -C "$work/author" push --quiet origin HEAD:main
  git -C "$work/author" rev-parse HEAD
}

new_server() {
  server=$work/server-$1
  git clone --quiet "$work/origin.git" "$server"
  touch "$server/infra/.env"
}

deploy() { # runs the server's script; sets $status and $output
  : >"$FAKE_LOG"
  status=0
  output=$("$server/infra/deploy.sh" "$@" 2>&1) || status=$?
}

fail() {
  echo "FAIL $scenario: $*" >&2
  echo "$output" >&2
  cat "$FAKE_LOG" >&2
  exit 1
}
passed() { echo "ok   $scenario"; }

deployed() { cat "$server/infra/.deployed" 2>/dev/null || true; }
checked_out() { git -C "$server" rev-parse HEAD; }
called() { grep -qE -- "$1" "$FAKE_LOG"; }
line_of() { grep -nE -- "$1" "$FAKE_LOG" | head -1 | cut -d: -f1 || fail "never called: $1"; }
started() { called "^$1 .* up -d --wait --wait-timeout"; }

expect_still_running() { # expect_still_running <sha>
  [[ $status != 0 ]] || fail "expected a failure"
  [[ $(deployed) == "$1" ]] || fail "recorded version changed"
  [[ $(checked_out) == "$1" ]] || fail "checkout was not restored"
}

a=$(publish a)
new_server main

scenario="first deploy goes live in order"
deploy
[[ $status == 0 && $(deployed) == "$a" && $(checked_out) == "$a" ]] || fail "not live"
build=$(line_of "^$a .* build$")
backup=$(line_of 'run --rm backup once')
migrate=$(line_of 'run --rm migrate')
doctor=$(line_of 'run --rm api photo doctor')
start=$(line_of 'up -d --wait --wait-timeout')
((build < backup && backup < migrate && migrate < doctor && doctor < start)) || fail "wrong order"
called 'caddy reload' || fail "Caddy was not reloaded"
passed

b=$(publish b)
scenario="a new commit replaces the old one and old images are removed"
FAKE_TAGS="ancient $a $b" deploy "$b"
[[ $status == 0 && $(deployed) == "$b" ]] || fail "not live"
called 'image rm photo-api:ancient' || fail "old image kept"
if called "image rm photo-api:($a|$b)"; then fail "removed an image needed for rollback"; fi
passed

c=$(publish c)
for step in " build" "caddy validate" "run --rm backup once" "run --rm migrate" "run --rm api photo doctor"; do
  scenario="failure at '${step# }' leaves the running version alone"
  FAKE_FAIL=$step deploy
  expect_still_running "$b"
  if started "$c"; then fail "switched versions anyway"; fi
  passed
done

scenario="an unhealthy release is rolled back"
FAKE_FAIL=wget FAKE_FAIL_TAG=$c deploy
expect_still_running "$b"
started "$c" || fail "new version was never started"
started "$b" || fail "previous version was not restarted"
[[ $output == *"$b is running again"* ]] || fail "rollback not reported"
passed

for worker in worker zip-worker; do
  scenario="an unstable $worker is rolled back"
  FAKE_FAIL="ps --status running -q $worker" FAKE_FAIL_TAG=$c deploy
  expect_still_running "$b"
  started "$b" || fail "previous version was not restarted"
  passed
done

scenario="services that do not start are rolled back"
FAKE_FAIL="up -d --wait --wait-timeout" FAKE_FAIL_TAG=$c deploy
expect_still_running "$b"
passed

scenario="a failed rollback asks for a person"
FAKE_FAIL=wget deploy
[[ $status != 0 && $output == *"manual attention"* ]] || fail "not reported"
passed

scenario="an unhealthy first release has nothing to go back to"
new_server fresh
FAKE_FAIL=wget deploy
[[ $status != 0 && -z $(deployed) && $output == *"nothing to roll back to"* ]] || fail "not reported"
passed

server=$work/server-main
scenario="a commit that is not on main is refused"
git -C "$work/author" checkout --quiet -b side
echo side >"$work/author/version"
git -C "$work/author" commit --quiet -am side
git -C "$work/author" push --quiet origin side
side=$(git -C "$work/author" rev-parse HEAD)
git -C "$server" fetch --quiet origin side
deploy "$side"
[[ $status != 0 && $output == *"not on main"* && ! -s $FAKE_LOG ]] || fail "not refused"
passed

scenario="local edits on the server stop the deploy"
echo edited >"$server/version"
deploy
[[ $status != 0 && $output == *"changed on the server"* && ! -s $FAKE_LOG ]] || fail "not refused"
passed

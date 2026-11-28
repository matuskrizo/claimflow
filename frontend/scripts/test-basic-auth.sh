#!/usr/bin/env sh
# Verifies the password protection of the frontend image (nginx basic auth).
# Usage: frontend/scripts/test-basic-auth.sh [image]   (default: claimflow-frontend)
set -eu

IMAGE="${1:-claimflow-frontend}"
PORT=18089
NAME="claimflow-auth-test-$$"
cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
wait_up() { for _ in 1 2 3 4 5 6 7 8 9 10; do status "http://127.0.0.1:$PORT/" >/dev/null && return 0; sleep 1; done; return 1; }
expect() { [ "$1" = "$2" ] && echo "ok   $3 -> $2" || { echo "FAIL $3: expected $1, got $2"; exit 1; }; }

# 1) Password set: everything requires it.
docker run -d --name "$NAME" -p "$PORT:8080" \
  -e API_UPSTREAM=http://127.0.0.1:9 -e BASIC_AUTH_USER=demo -e 'BASIC_AUTH_PASSWORD=s3cret pass!' \
  "$IMAGE" >/dev/null
wait_up
expect 401 "$(status "http://127.0.0.1:$PORT/")" "UI without password"
expect 401 "$(status "http://127.0.0.1:$PORT/api/claims")" "API without password"
expect 401 "$(status -u 'demo:wrong' "http://127.0.0.1:$PORT/")" "wrong password"
expect 200 "$(status -u 'demo:s3cret pass!' "http://127.0.0.1:$PORT/")" "correct password"
# Upload limit: a burst of 10 uploads passes to the backend, the rest gets 429.
codes=""
for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
  codes="$codes $(status -u 'demo:s3cret pass!' -X POST "http://127.0.0.1:$PORT/api/claims")"
done
case "$codes" in *429*) echo "ok   upload burst limited ->$codes" ;; *) echo "FAIL no 429 in:$codes"; exit 1 ;; esac
cleanup

# 2) Only one of the two variables set: refuse to start (fail closed, never silently public).
docker run -d --name "$NAME" -e API_UPSTREAM=http://127.0.0.1:9 -e BASIC_AUTH_USER=demo "$IMAGE" >/dev/null
sleep 3
running="$(docker inspect -f '{{.State.Running}}' "$NAME")"
expect false "$running" "user without password -> container stops"
cleanup

# 3) No variables (local make up): open.
docker run -d --name "$NAME" -p "$PORT:8080" -e API_UPSTREAM=http://127.0.0.1:9 "$IMAGE" >/dev/null
wait_up
expect 200 "$(status "http://127.0.0.1:$PORT/")" "no auth configured (local dev)"
echo "All basic-auth checks passed."

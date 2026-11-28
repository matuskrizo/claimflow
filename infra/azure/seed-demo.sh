#!/usr/bin/env bash
# Upload a small, varied set of demo claims to a running ClaimFlow (Azure or local), so the app
# is not empty when someone opens it. Each upload runs the full pipeline (~0.01 USD with Claude).
#
# Usage: ./infra/azure/seed-demo.sh <app-url> [--dry-run]
#   BASIC_AUTH_USER / BASIC_AUTH_PASSWORD: credentials of the password-protected app (if any)
# Examples:
#   BASIC_AUTH_PASSWORD=... ./infra/azure/seed-demo.sh https://claimflow-web.<...>.azurecontainerapps.io
#   ./infra/azure/seed-demo.sh http://localhost:8081 --dry-run
set -euo pipefail

URL="${1:?Usage: seed-demo.sh <app-url> [--dry-run]}"
DRY_RUN="${2:-}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# One example per interesting path through the rules (9 files: below the burst limit of 10).
FILES=(
  backend/evals/dataset/case_01.pdf   # small motor claim -> fast track
  backend/evals/dataset/case_07.pdf   # policy 5 days old -> fraud investigation
  backend/evals/dataset/case_11.pdf   # burglary, AI suspicion only -> handler queue with warning
  backend/evals/dataset/case_13.pdf   # 38 000 EUR fire -> senior adjuster
  backend/evals/dataset/case_27.pdf   # no policy number -> manual review
  demo-pdf/demo_02.pdf                # repair-shop quote with many amounts
  demo-pdf/demo_06.pdf                # medical report -> health claims
  demo-pdf/demo_10.pdf                # hidden prompt injection + new policy -> investigation
  demo-pdf/demo_14.pdf                # company liability, 46 500 EUR -> senior adjuster
)

AUTH=()
if [ -n "${BASIC_AUTH_PASSWORD:-}" ]; then
  AUTH=(-u "${BASIC_AUTH_USER:-claimflow}:${BASIC_AUTH_PASSWORD}")
fi

# Fail early with a clear message instead of a bare 401 on the first upload.
if [ "$DRY_RUN" != "--dry-run" ]; then
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 ${AUTH[@]+"${AUTH[@]}"} "$URL/api/health")"
  if [ "$code" = "401" ]; then
    if [ -z "${BASIC_AUTH_PASSWORD:-}" ]; then
      echo "The app is password-protected: export BASIC_AUTH_PASSWORD (and BASIC_AUTH_USER if not 'claimflow')." >&2
    else
      echo "Wrong user name or password for $URL (user: ${BASIC_AUTH_USER:-claimflow})." >&2
    fi
    exit 1
  elif [ "$code" != "200" ]; then
    echo "The app at $URL is not healthy (HTTP $code). Check: az containerapp logs show -n claimflow-api -g claimflow-rg" >&2
    exit 1
  fi
fi

for f in "${FILES[@]}"; do
  [ -f "$ROOT/$f" ] || { echo "missing $f" >&2; exit 1; }
  if [ "$DRY_RUN" = "--dry-run" ]; then
    echo "would upload $f"
    continue
  fi
  response="$(curl -sS --fail-with-body ${AUTH[@]+"${AUTH[@]}"} -F "file=@$ROOT/$f;type=application/pdf" \
    "$URL/api/claims")"
  echo "$response" | python3 -c '
import json, sys
c = json.load(sys.stdin)
r = c.get("routing") or {}
print("%s: %s (%s)" % (c.get("filename"), r.get("route"), r.get("rule")))'
done

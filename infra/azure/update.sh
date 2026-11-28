#!/usr/bin/env bash
# Roll the running Container Apps to new images (after the "Publish images" workflow pushed them).
#
# Usage: GH_USER=<github-user> ./infra/azure/update.sh [tag] [resource-group]
#   tag: sha-<commit> from the workflow (recommended) or latest (default)
# Data (claims, original PDFs) lives on Azure Files and is kept.
set -euo pipefail

TAG="${1:-latest}"
RG="${2:-claimflow-rg}"
: "${GH_USER:?Set GH_USER to your GitHub user name}"
SUFFIX="r$(date +%s)"  # forces a new revision, so ':latest' is pulled again

for app in api web; do
  image="backend"; [ "$app" = "web" ] && image="frontend"
  az containerapp update --name "claimflow-$app" --resource-group "$RG" \
    --image "ghcr.io/${GH_USER}/claimflow-${image}:${TAG}" --revision-suffix "$SUFFIX" \
    --output none
  echo "claimflow-$app -> claimflow-${image}:${TAG}"
done

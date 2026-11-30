#!/usr/bin/env bash
# Deploy ClaimFlow to Azure Container Apps.
#
# Prerequisites:
#   - Azure CLI logged in (az login) and a subscription selected
#   - Images pushed to a registry, e.g. GitHub Container Registry:
#       docker build -t ghcr.io/<user>/claimflow-backend:latest backend && docker push ...
#       docker build -t ghcr.io/<user>/claimflow-frontend:latest frontend && docker push ...
#     (make the GHCR packages public, or add registry credentials to main.bicep)
#   - ANTHROPIC_API_KEY exported in your shell
#   - BASIC_AUTH_PASSWORD exported (min. 12 characters): the app is always password-protected.
#     Optional BASIC_AUTH_USER (default: claimflow).
#
# Usage: GH_USER=<github-user> ./infra/azure/deploy.sh [resource-group] [location]
set -euo pipefail

RG="${1:-claimflow-rg}"
LOCATION="${2:-westeurope}"
: "${GH_USER:?Set GH_USER to your GitHub user name}"
: "${ANTHROPIC_API_KEY:?Export ANTHROPIC_API_KEY first}"
: "${BASIC_AUTH_PASSWORD:?Export BASIC_AUTH_PASSWORD (min. 12 characters) to protect the app}"
BASIC_AUTH_USER="${BASIC_AUTH_USER:-claimflow}"

# Reuse an existing group: its location is only metadata, resources go to $LOCATION below.
az group show --name "$RG" --output none 2>/dev/null \
  || az group create --name "$RG" --location "$LOCATION" --output none

az deployment group create \
  --resource-group "$RG" \
  --template-file "$(dirname "$0")/main.bicep" \
  --parameters \
      location="$LOCATION" \
      backendImage="ghcr.io/${GH_USER}/claimflow-backend:latest" \
      frontendImage="ghcr.io/${GH_USER}/claimflow-frontend:latest" \
      anthropicApiKey="$ANTHROPIC_API_KEY" \
      basicAuthUser="$BASIC_AUTH_USER" \
      basicAuthPassword="$BASIC_AUTH_PASSWORD" \
  --query properties.outputs.url.value --output tsv

echo "Note: one replica per app is always running (minReplicas 1) - no cold start, but it is billed while idle."
echo "Clean up when done: az group delete --name $RG --yes"

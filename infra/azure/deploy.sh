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
#
# Usage: GH_USER=<github-user> ./infra/azure/deploy.sh [resource-group] [location]
set -euo pipefail

RG="${1:-claimflow-rg}"
LOCATION="${2:-westeurope}"
: "${GH_USER:?Set GH_USER to your GitHub user name}"
: "${ANTHROPIC_API_KEY:?Export ANTHROPIC_API_KEY first}"

az group create --name "$RG" --location "$LOCATION" --output none

az deployment group create \
  --resource-group "$RG" \
  --template-file "$(dirname "$0")/main.bicep" \
  --parameters \
      backendImage="ghcr.io/${GH_USER}/claimflow-backend:latest" \
      frontendImage="ghcr.io/${GH_USER}/claimflow-frontend:latest" \
      anthropicApiKey="$ANTHROPIC_API_KEY" \
  --query properties.outputs.url.value --output tsv

echo "Tip: scale-to-zero is on (minReplicas 0) - the first request after idle takes a few seconds."
echo "Clean up when done: az group delete --name $RG --yes"

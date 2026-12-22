#!/bin/zsh
# Rebuild InsightDock (with the Oracle add-on) in Azure and roll it out to the public app.
# Usage: deploy/azure/redeploy.sh v2      (any new tag; run from anywhere, after `az login`)
set -euo pipefail
TAG=${1:?give a new image tag, e.g. v2}
cd "$(dirname "$0")/../.."
source ~/.insightdock-azure/secrets.env          # server and registry names (private file, not in git)
az acr build -r "$ACR_NAME" -t "insightdock:$TAG" -f Dockerfile.azure . --only-show-errors -o none
az containerapp update -n insightdock -g rg-insightdock --image "$ACR_NAME.azurecr.io/insightdock:$TAG" \
  --only-show-errors --query properties.configuration.ingress.fqdn -o tsv

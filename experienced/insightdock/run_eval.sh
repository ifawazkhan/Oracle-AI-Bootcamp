#!/usr/bin/env bash
# Run the Day 4 evaluation with InsightDock's Python and the same Oracle settings as run_oracle_sh.sh.
set -euo pipefail
BOOTCAMP="$(cd "$(dirname "$0")/../.." && pwd)"
INSIGHTDOCK="${INSIGHTDOCK_DIR:-$HOME/project_batch_5}"
export CHATBOT_MODE=local CHATBOT_SOURCE=mysql CHATBOT_DATABASE=oracle_sh CHATBOT_TABLE=sales
export CHATBOT_SCOPE=schema CHATBOT_ALLOW_MUTATIONS=false
export ORACLE_DOCS_DIR="$BOOTCAMP/docs" ORACLE_DOCS_CACHE="$BOOTCAMP/outputs/cache" INSIGHTDOCK_DIR="$INSIGHTDOCK"
cd "$INSIGHTDOCK"
exec .venv/bin/python "$BOOTCAMP/experienced/insightdock/eval_insightdock.py"

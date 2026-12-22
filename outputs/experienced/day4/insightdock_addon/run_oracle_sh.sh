#!/usr/bin/env bash
# InsightDock in Oracle SH mode (bootcamp, experienced Day 4).
# These settings apply to this run only and override .env; your normal InsightDock setup is unchanged.
#   data:      MySQL database oracle_sh (all 9 tables), READ-ONLY
#   documents: Oracle SH README + Oracle FY2026 10-K from the bootcamp's docs/ folder
# Opens on http://127.0.0.1:8502 so it can run next to the normal app (8501).
set -euo pipefail
cd "$(dirname "$0")"
BOOTCAMP="${ORACLE_BOOTCAMP_DIR:-$HOME/oracle-ai-bootcamp}"

export CHATBOT_MODE=local
export CHATBOT_SOURCE=mysql
export CHATBOT_DATABASE=oracle_sh
export CHATBOT_TABLE=sales
export CHATBOT_SCOPE=schema
export CHATBOT_ALLOW_MUTATIONS=false
export ORACLE_DOCS_DIR="$BOOTCAMP/docs"
export ORACLE_DOCS_CACHE="$BOOTCAMP/outputs/cache"

exec .venv/bin/python -m streamlit run oracle_app.py --server.address 127.0.0.1 --server.port 8502

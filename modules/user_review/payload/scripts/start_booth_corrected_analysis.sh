#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export AVATAR_SYSTEM_ROOT="$ROOT" PROJECT_ROOT="$ROOT" BOOTH_OPTIONAL2=1 DEPB_AUTO_START_WORKERS=0
export BOOTH_ANALYSIS_MODE=corrected PORT=7863
export OPENAI_BASE_URL="${OPENAI_BASE_URL:-https://openrouter.ai/api/v1}"
export LLM_MODEL="${LLM_MODEL:-nvidia/nemotron-3.5-lightning:free}"
if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  read -r -s -p "OpenRouter API Key (hidden): " OPENAI_API_KEY
  echo
  export OPENAI_API_KEY
fi
[[ -n "$OPENAI_API_KEY" ]] || { echo "Missing API key"; exit 1; }
cd "$ROOT"
exec bash "$ROOT/scripts/avatar.sh" 3depb

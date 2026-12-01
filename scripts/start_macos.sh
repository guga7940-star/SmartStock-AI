#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
"$ROOT/scripts/install_macos.sh"

VENV="$ROOT/.venv/bin"
"$VENV/python" "$ROOT/scripts/prepare.py"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama is not installed. Install the macOS app from https://ollama.com/download/mac or run: brew install --cask ollama"
  echo "After installation, run: ollama pull qwen2.5:3b"
else
  OLLAMA_URL="$(sed -n 's/^OLLAMA_URL=//p' .env | tail -n 1 | tr -d '\"')"
  if [[ -z "$OLLAMA_URL" ]]; then OLLAMA_URL="http://localhost:11434"; fi
  if ! curl --silent --fail "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
    if [[ "$OLLAMA_URL" == "http://localhost:11434" || "$OLLAMA_URL" == "http://127.0.0.1:11434" ]]; then
      nohup ollama serve >"$ROOT/.ollama.log" 2>&1 &
      for _ in {1..30}; do
        curl --silent --fail "$OLLAMA_URL/api/tags" >/dev/null 2>&1 && break
        sleep 1
      done
    fi
  fi
  if curl --silent --fail "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
    echo "Ollama API responds at $OLLAMA_URL."
  else
    echo "Ollama is installed but not responding at $OLLAMA_URL; local AI will report unavailable until its service starts."
  fi
  MODEL="$(sed -n 's/^OLLAMA_MODEL=//p' .env | tail -n 1 | tr -d '\"')"
  if [[ -z "$MODEL" ]]; then MODEL="qwen2.5:3b"; fi
  if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -Fxq "$MODEL"; then
    echo "Ollama model $MODEL is installed."
  else
    echo "Ollama model $MODEL is not installed. Download only after approving the model download: ollama pull $MODEL"
  fi
fi

API_HOST="$(printenv API_HOST || echo 127.0.0.1)"
API_PORT="$(printenv API_PORT || echo 8000)"
STREAMLIT_PORT="$(printenv STREAMLIT_PORT || echo 8501)"
"$VENV/python" -m uvicorn backend.main:app --host "$API_HOST" --port "$API_PORT" &
API_PID=$!
cleanup() { kill "$API_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
READY=0
for _ in {1..30}; do
  if curl --silent --fail "http://127.0.0.1:$API_PORT/health" >/dev/null 2>&1; then READY=1; break; fi
  if ! kill -0 "$API_PID" 2>/dev/null; then break; fi
  sleep 1
done
if [[ "$READY" != "1" ]]; then
  echo "FastAPI did not become ready. See the backend output above." >&2
  exit 1
fi
echo "FastAPI ready: http://127.0.0.1:$API_PORT/docs"
echo "Streamlit: http://localhost:$STREAMLIT_PORT"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
"$VENV/python" -m streamlit run app/main.py --server.headless true --server.address 127.0.0.1 --server.port "$STREAMLIT_PORT"

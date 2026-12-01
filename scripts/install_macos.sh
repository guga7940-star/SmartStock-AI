#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PIP_CACHE_DIR="$ROOT/.cache/pip"
mkdir -p "$PIP_CACHE_DIR"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This installer is for macOS." >&2
  exit 1
fi
PYTHON="$(command -v python3 || true)"
if [[ -z "$PYTHON" ]]; then
  echo "Python 3.11 or newer is required. Install it from https://www.python.org/downloads/macos/ or with Homebrew: brew install python@3.12" >&2
  exit 1
fi
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3,11):
    raise SystemExit("Python 3.11 or newer is required.")
print(f"Using Python {sys.version.split()[0]}")
PY

CREATED_ENV=0
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  "$PYTHON" -m venv "$ROOT/.venv"
  CREATED_ENV=1
fi
if [[ "$CREATED_ENV" == "1" ]]; then
  "$ROOT/.venv/bin/python" -m pip install -q --upgrade pip
fi
REQ_HASH="$(shasum -a 256 "$ROOT/requirements.txt" | awk '{print $1}')"
HASH_FILE="$ROOT/.venv/.requirements.sha256"
if [[ ! -f "$HASH_FILE" || "$(cat "$HASH_FILE")" != "$REQ_HASH" ]]; then
  "$ROOT/.venv/bin/python" -m pip install -q -r "$ROOT/requirements.txt"
  printf '%s\n' "$REQ_HASH" > "$HASH_FILE"
else
  echo "Python requirements unchanged; skipping package installation."
fi

if [[ ! -f "$ROOT/.env" ]]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  echo "Created .env. It contains no credentials."
fi
chmod 600 "$ROOT/.env"
echo "Python dependencies installed."

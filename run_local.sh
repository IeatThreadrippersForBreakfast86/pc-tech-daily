#!/usr/bin/env bash
# One command to run the pipeline locally.
#
#   ./run_local.sh                     build the next unused topic (no upload)
#   ./run_local.sh --topic 4           build a specific topic
#   ./run_local.sh --list-topics       show topics and upload history
#   ./run_local.sh --publish           build and upload (needs YT_* variables)
#   ./run_local.sh --auth --client-id ID --client-secret SECRET
#                                      get a YouTube refresh token
#
# Optional: put YT_CLIENT_ID=..., YT_CLIENT_SECRET=..., YT_REFRESH_TOKEN=... in a .env file.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  PY="python"
fi

if [ ! -d .venv ]; then
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate

python -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
python -m pip install --quiet -r requirements.txt

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

exec python run.py "$@"

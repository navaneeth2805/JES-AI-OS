#!/usr/bin/env bash
set -euo pipefail
export JES_HYBRID=0
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8765

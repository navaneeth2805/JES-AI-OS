#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python doctor.py
printf '%s\n' 'Install and start Ollama separately, then run: ollama pull qwen3:4b-instruct' 'Start with ./start.sh or ./start-platform.sh.'

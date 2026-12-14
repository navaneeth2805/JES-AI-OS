#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export JES_ACCOUNTS=1
exec bash start.sh

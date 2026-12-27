#!/bin/sh
# Linux / macOS: ./start_gateway.sh [opzioni del gateway]
cd "$(dirname "$0")" || exit 1
exec python3 run_gateway.py "$@"

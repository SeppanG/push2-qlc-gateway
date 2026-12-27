#!/bin/bash
# macOS: doppio clic per avviare il gateway
cd "$(dirname "$0")" || exit 1
python3 run_gateway.py "$@"
echo
read -r -p "Gateway terminato. Premi Invio per chiudere..."

#!/bin/sh
# Use "sh scripts/check.sh" with the Python environment activated.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
  ""|--sepolia) ;;
  *) echo "Usage: sh scripts/check.sh [--sepolia]" >&2; exit 2;;
esac
python -m unittest -v test_dashboard
cd compute
forge test
python -m unittest -v test_worker test_protocol integration_cycle
if [ "${1:-}" = --sepolia ]; then
    python check_sepolia.py
    FOUNDRY_TEST=integration forge test --match-contract BaseSepoliaTest -vv
fi

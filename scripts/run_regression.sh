#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    echo 'Usage: bash scripts/run_regression.sh OUTPUT_DIRECTORY' >&2
    exit 2
fi

repository=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
exec python3 "$repository/scripts/run_regression.py" "$1"

#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PYTHONUTF8=1 MPLCONFIGDIR="$PWD/.mpl-cache"
if [[ ! -x .venv/bin/python ]]; then
    python3.12 -m venv .venv
fi
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v

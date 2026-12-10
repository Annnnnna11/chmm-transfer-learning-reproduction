#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PYTHONUTF8=1 MPLCONFIGDIR="$PWD/.mpl-cache"
export OPENBLAS_NUM_THREADS="${CHMM_BLAS_THREADS:-1}"
export OMP_NUM_THREADS="$OPENBLAS_NUM_THREADS" MKL_NUM_THREADS="$OPENBLAS_NUM_THREADS"
exec .venv/bin/python -m chmm_repro.formal --bootstrap-finished "$@"

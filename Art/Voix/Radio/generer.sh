#!/usr/bin/env bash
set -eu
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
export NUMBA_CACHE_DIR="${TMPDIR:-/tmp}/signal-perdu-numba-$UID"
exec "$HOME/Modeles/voix/chatterbox-env/.venv/bin/python" "$(dirname "$0")/generer.py" "$@"

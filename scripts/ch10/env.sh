#!/usr/bin/env bash
# Source before training/serving. All new ML files remain in this checkout.
MEWHELP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export MEWHELP_ML_ROOT="$MEWHELP_ROOT/.local-ml"
export TMPDIR="$MEWHELP_ML_ROOT/tmp"
export UV_CACHE_DIR="$MEWHELP_ML_ROOT/cache/uv"
export HF_HOME="$MEWHELP_ML_ROOT/cache/huggingface"
export XDG_CACHE_HOME="$MEWHELP_ML_ROOT/cache"
export TORCH_HOME="$MEWHELP_ML_ROOT/cache/torch"
export TRITON_CACHE_DIR="$MEWHELP_ML_ROOT/cache/triton"
export CUDA_CACHE_PATH="$MEWHELP_ML_ROOT/cache/cuda"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
export PYTHONPATH="$MEWHELP_ROOT${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p "$TMPDIR" "$UV_CACHE_DIR" "$HF_HOME" "$TORCH_HOME" "$TRITON_CACHE_DIR" "$CUDA_CACHE_PATH"

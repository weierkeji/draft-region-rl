#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
python3 src/figures.py
python3 src/render.py "$@"
python3 src/overview.py

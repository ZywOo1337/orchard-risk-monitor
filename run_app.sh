#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
export PYTHONUTF8=1
python -m streamlit run app/app.py

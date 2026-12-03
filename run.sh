#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/backend"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

if [[ ! -f models/CNN.pkl ]]; then
  .venv/bin/python train_demo_model.py
fi

exec .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000

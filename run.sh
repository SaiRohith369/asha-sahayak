#!/usr/bin/env bash
# Start the app: ./run.sh   (then open http://localhost:5000)
cd "$(dirname "$0")"
[ -f data/register.csv ] || python3 scripts/make_sample_data.py
python3 -m asha.app

#!/bin/sh
cd "$(dirname "$0")" || exit 1
python -m pip install -r requirements-web.txt
python webapp.py

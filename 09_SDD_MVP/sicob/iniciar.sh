#!/usr/bin/env bash
# Instala dependencias, crea la base con datos sintéticos de demostración y abre el SICOB en http://localhost:8000
set -e
cd "$(dirname "$0")/backend"
python3 -m pip install -q -r requirements.txt
[ -f sicob.db ] || python3 -m app.seed --demo
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000

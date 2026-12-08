#!/usr/bin/env bash
# Ejecuta la suite de pruebas y deja la evidencia en backend/test-results/
set -e
cd "$(dirname "$0")/backend"
mkdir -p test-results
python3 -m pytest -v --junitxml=test-results/junit.xml | tee test-results/pytest_salida.txt
python3 ../tools/reporte_pruebas.py

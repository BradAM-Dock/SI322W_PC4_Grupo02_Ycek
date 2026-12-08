@echo off
REM Instala dependencias, crea la base con datos sintéticos y abre el SICOB en http://localhost:8000
cd /d "%~dp0backend"
py -m pip install -q -r requirements.txt
if not exist sicob.db py -m app.seed --demo
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000

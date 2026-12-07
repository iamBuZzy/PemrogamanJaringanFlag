@echo off
title MNMS - MikroTik Network Management System (Python Flask)
cd /d "%~dp0"

echo [MNMS] Menjalankan server Python Flask (HTTPS REST API)...
python run.py
pause

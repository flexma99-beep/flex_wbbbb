@echo off
cd /d "%~dp0"
python -m pip install -r requirements-web.txt
set ADMIN_PASSWORD=flex01030
python webapp.py
pause

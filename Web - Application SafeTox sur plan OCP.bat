@echo off
cd /d "%~dp0"
python -m Interface_web.safetox_web
if errorlevel 1 pause

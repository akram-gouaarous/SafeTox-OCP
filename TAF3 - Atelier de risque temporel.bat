@echo off
cd /d "%~dp0"
python TAF3_Propagation\app_temporel.py
if errorlevel 1 pause

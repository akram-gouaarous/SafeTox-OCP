@echo off
cd /d "%~dp0"
python TAF4_Evacuation\evacuation_app.py
if errorlevel 1 pause

@echo off
cd /d "%~dp0"
python classifier_plan.py --edit
if errorlevel 1 pause

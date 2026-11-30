@echo off
cd /d "%~dp0"
python TAF2_Plan\plan_ocp\classifier_plan.py --edit
if errorlevel 1 pause

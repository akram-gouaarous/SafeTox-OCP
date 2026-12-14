@echo off
setlocal
pushd "%~dp0" || goto failed
if not exist "Interface_web\safetox_web.py" (
  echo Extraire tout le dossier ZIP avant de lancer SafeTox.
  goto failed
)
if exist "runtime\python.exe" (
  "runtime\python.exe" -m Interface_web.safetox_web
  goto finished
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
  py -3 -m Interface_web.safetox_web
  goto finished
)
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 (
  echo Python 3.10 ou plus recent est requis. Utilisez le ZIP Windows avec Python inclus.
  goto failed
)
python -m Interface_web.safetox_web
:finished
if errorlevel 1 goto failed
exit /b 0
:failed
pause
exit /b 1

@echo off
cd /d "%~dp0"
title Tinig Studio self-test
if not exist .venv\Scripts\python.exe (
  echo   Tinig Studio isn't installed yet. Double-click install.bat first.
  pause & exit /b 1
)
set "HF_HOME=%~dp0models"
echo.
echo   Testing every part of Tinig Studio with the real AI models.
echo   The first run downloads about 10 GB, so it can take a while.
echo.
.venv\Scripts\python.exe -m server.selftest
echo.
pause

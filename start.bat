@echo off
cd /d "%~dp0"
title Tinig Studio
if not exist .venv\Scripts\python.exe (
  echo   Tinig Studio isn't installed yet. Double-click install.bat first.
  pause & exit /b 1
)
rem Keep model downloads inside this folder so they are easy to find and delete.
set "HF_HOME=%~dp0models"
.venv\Scripts\python.exe -m server.main
pause

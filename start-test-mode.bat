@echo off
cd /d "%~dp0"
title Tinig Studio (test mode)
rem Opens the app with fake audio and no AI models, to check that everything works.
set "TINIG_MOCK=1"
start "" http://127.0.0.1:7860
.venv\Scripts\python.exe -m server.main
pause

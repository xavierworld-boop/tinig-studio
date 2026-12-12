@echo off
setlocal
cd /d "%~dp0"
title Tinig Studio setup
echo.
echo   Tinig Studio setup
echo   This installs Python and the AI libraries into this folder only.
echo   It downloads about 4 GB and can take 10 to 30 minutes.
echo.

rem ---- 1. uv: a small tool that installs the right Python for us
where uv >nul 2>nul
if errorlevel 1 (
  echo   Installing uv...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
where uv >nul 2>nul
if errorlevel 1 (
  echo   Could not install uv. Check your internet connection and run install.bat again.
  pause & exit /b 1
)

rem ---- 2. pick the right PyTorch build for the graphics card
set "TORCH_INDEX=https://download.pytorch.org/whl/cu126"
set "GPU_NAME=none"
for /f "delims=" %%g in ('nvidia-smi --query-gpu^=name --format^=csv^,noheader 2^>nul') do set "GPU_NAME=%%g"
echo   Graphics card: %GPU_NAME%
echo %GPU_NAME% | findstr /i /c:"RTX 50" /c:"Blackwell" /c:"RTX PRO 6000" /c:"RTX PRO 5000" /c:"RTX PRO 4000" >nul && set "TORCH_INDEX=https://download.pytorch.org/whl/cu128"
if "%GPU_NAME%"=="none" (
  echo   No NVIDIA graphics card found. Tinig will run on the processor, which is very slow.
  set "TORCH_INDEX=https://download.pytorch.org/whl/cpu"
)

rem ---- 3. Python 3.11 in a private folder (.venv)
uv venv .venv --python 3.11
if errorlevel 1 ( echo   Could not create the Python environment. & pause & exit /b 1 )

rem ---- 4. libraries
echo   Installing AI libraries. This is the long part.
uv pip install --python .venv\Scripts\python.exe torch torchaudio torchcodec -r requirements.txt --extra-index-url %TORCH_INDEX% --index-strategy unsafe-best-match
if errorlevel 1 (
  echo.
  echo   The full install hit a problem. Trying a lighter install without VoxCPM's optional extras...
  uv pip install --python .venv\Scripts\python.exe torch torchaudio -r requirements-lite.txt --extra-index-url %TORCH_INDEX% --index-strategy unsafe-best-match
  if errorlevel 1 ( echo   Installing libraries failed. Scroll up to see the error, then run install.bat again. & pause & exit /b 1 )
  uv pip install --python .venv\Scripts\python.exe --no-deps voxcpm
)

echo.
.venv\Scripts\python.exe -c "import torch; ok=torch.cuda.is_available(); print('  GPU ready:', torch.cuda.get_device_name(0) if ok else 'no, running on CPU')"
echo.
echo   Done. Double-click start.bat to open Tinig Studio.
echo   The first time you generate, the AI models download (about 10 GB in total).
pause

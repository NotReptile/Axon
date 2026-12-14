@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "web\dist\index.html" goto setup
if not exist "models\Qwen3.5-0.8B\*.safetensors" goto setup
".venv\Scripts\python.exe" -m axon.server --open
if errorlevel 1 pause
exit /b
:setup
echo Axon needs its local environment, model, and UI build. See README.md for setup.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
call D-env.cmd
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "dist\index.html" goto setup
if not exist "%FLOW_DATA%\flow.db" .venv\Scripts\python.exe store.py
if errorlevel 1 goto setup
echo FlowFiles Real Estate
echo Open http://127.0.0.1:8767 or use the dedicated browser window.
echo Press Ctrl+C here to stop the server.
.venv\Scripts\python.exe launch.py
pause
exit /b
:setup
echo See README.md for installation.
pause

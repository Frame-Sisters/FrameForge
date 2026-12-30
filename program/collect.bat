@echo off
set "PY=%~dp0.venv\Scripts\python.exe"
set "YT=%~dp0"
if not exist "%PY%" (
  set "PY=%~dp0..\.venv\Scripts\python.exe"
  set "YT=%~dp0..\data\youtube\"
)
chcp 65001 >nul
set "URL=%~1"
if "%~1"=="" set /p "URL=YouTube channel URL (empty = update all collected channels): "
if defined URL (
  "%PY%" "%~dp0collect.py" "%URL%"
) else (
  "%PY%" "%~dp0collect.py"
)
pause

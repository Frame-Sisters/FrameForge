@echo off
set "PY=%~dp0.venv\Scripts\pythonw.exe"
set "YT=%~dp0"
if not exist "%PY%" (
  set "PY=%~dp0..\.venv\Scripts\pythonw.exe"
  set "YT=%~dp0..\data\youtube\"
)
start "" /d "%~dp0" "%PY%" -X utf8 "%~dp0forge.py"

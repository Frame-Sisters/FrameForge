@echo off
set "PY=%~dp0.venv\Scripts\python.exe"
set "YT=%~dp0"
if not exist "%PY%" (
  set "PY=%~dp0..\.venv\Scripts\python.exe"
  set "YT=%~dp0..\data\youtube\"
)
"%PY%" "%~dp0frameforge.py" %* -o "%YT%output"
pause

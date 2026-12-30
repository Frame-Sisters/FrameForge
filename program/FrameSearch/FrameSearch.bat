@echo off
rem Frame Search. Uses the Python of the FrameForge folder one level up (read only).
set "PY=%~dp0..\.venv\Scripts\pythonw.exe"
if not exist "%PY%" set "PY=%~dp0..\..\.venv\Scripts\pythonw.exe"
if not exist "%PY%" (
  echo Python was not found: %PY%
  echo This folder must be inside the FrameForge folder "Project FF".
  pause
  exit /b 1
)
start "" /d "%~dp0." "%PY%" -X utf8 -B "%~dp0run.py"

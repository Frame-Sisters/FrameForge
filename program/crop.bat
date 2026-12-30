@echo off
set "PY=%~dp0.venv\Scripts\python.exe"
set "YT=%~dp0"
if not exist "%PY%" (
  set "PY=%~dp0..\.venv\Scripts\python.exe"
  set "YT=%~dp0..\data\youtube\"
)
chcp 65001 >nul
title FrameForge crop
"%PY%" -X utf8 "%~dp0crop.py" %*
if not errorlevel 1 start "" "%YT%cropped\cropped.html"
pause

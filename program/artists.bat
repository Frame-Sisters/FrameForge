@echo off
set "PY=%~dp0.venv\Scripts\python.exe"
set "YT=%~dp0"
if not exist "%PY%" (
  set "PY=%~dp0..\.venv\Scripts\python.exe"
  set "YT=%~dp0..\data\youtube\"
)
chcp 65001 >nul
title FrameForge artist
"%PY%" -X utf8 "%~dp0artists.py"
if errorlevel 1 pause

@echo off
rem Builds FrameForge.exe next to forge.py with the compiler that comes with Windows.
set "TOP=%~dp0.."
if exist "%~dp0..\..\app\forge.py" if exist "%~dp0..\..\handover\" set "TOP=%~dp0..\.."
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /codepage:65001 /optimize "/win32icon:%~dp0..\studio\icon.ico" /reference:System.Windows.Forms.dll "/out:%TOP%\FrameForge.exe" "%~dp0FrameForge.cs"

@echo off
rem Builds FrameSearch.exe beside FrameForge.exe with the compiler that comes with Windows.
set "TOP=%~dp0..\.."
if exist "%~dp0..\..\..\app\forge.py" if exist "%~dp0..\..\..\handover\" set "TOP=%~dp0..\..\.."
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /codepage:65001 /optimize "/win32icon:%~dp0..\icon.ico" /reference:System.Windows.Forms.dll "/out:%TOP%\FrameSearch.exe" "%~dp0FrameSearch.cs"

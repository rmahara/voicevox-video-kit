@echo off
rem Usage: install.bat [folder to put VOICEVOX in]
setlocal
rem PowerShell 7 leaves its own module path here, which breaks Windows PowerShell.
set "PSModulePath="
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" %*
set "RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %RESULT%

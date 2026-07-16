@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download_drive.ps1" %*
exit /b %ERRORLEVEL%

@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_team_package.ps1"
if errorlevel 1 echo Installation failed. Read the message above. Existing installations were not replaced.
pause

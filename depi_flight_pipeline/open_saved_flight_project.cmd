@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\open_project.ps1" %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Project launch did not finish. See outputs\open_project.log and outputs\powerbi_refresh_status.json.
pause
exit /b 1

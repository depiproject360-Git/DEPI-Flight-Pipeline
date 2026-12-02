@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\open_project.ps1" %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Resume did not finish. Read the error above and outputs\resume_flight_project.log.
pause
exit /b 1

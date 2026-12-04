@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0depi_flight_pipeline\scripts\open_project.ps1" %*
if errorlevel 1 (
  echo Project launch finished with errors. See "%~dp0depi_flight_pipeline\outputs\open_project.log".
  pause
  exit /b 1
)
exit /b 0

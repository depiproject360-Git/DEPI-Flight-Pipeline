@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0depi_flight_pipeline\scripts\open_project.ps1" %*
if errorlevel 1 (
  echo Project launch finished with errors. Read the messages above.
  pause
  exit /b 1
)
exit /b 0

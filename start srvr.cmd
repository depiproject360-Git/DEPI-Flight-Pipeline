@echo off
setlocal
cd /d "%~dp0"
echo Starting Azure VM and project services. Please wait...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0depi_flight_pipeline\deployment\azure\control_demo.ps1" -Action start
if errorlevel 1 (
  echo START FAILED. See the error above.
) else (
  echo Server and services started successfully.
  start "" "https://rahhal-depi-616e6bab.belgiumcentral.cloudapp.azure.com"
)
pause

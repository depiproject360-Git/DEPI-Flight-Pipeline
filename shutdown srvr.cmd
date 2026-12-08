@echo off
setlocal
cd /d "%~dp0"
echo Stopping project services and deallocating the Azure VM. Please wait...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0depi_flight_pipeline\deployment\azure\control_demo.ps1" -Action stop
if errorlevel 1 (
  echo SHUTDOWN FAILED. Check Azure VM status before leaving.
) else (
  echo Azure VM deallocated. Compute billing stopped; stored disks still incur charges.
)
pause

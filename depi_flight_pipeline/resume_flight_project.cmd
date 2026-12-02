@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\resume_flight_project.ps1" -OpenPortal
if errorlevel 1 pause

@echo off
rem Double-click to install. See README.md if Windows shows a warning.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
if errorlevel 1 (
  pause
  exit /b 1
)

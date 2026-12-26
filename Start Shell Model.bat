@echo off
rem Double-click to start the shell-model interface. Close this window to stop it.
title Shell model calculations
set "ENV=%~dp0tools\env"
if not exist "%~dp0kshell\bin\kshell.exe" (
  echo Run "Install on Windows.bat" first.
  pause
  exit /b 1
)
set "PATH=%ENV%;%ENV%\Library\bin;%SystemRoot%\System32"
set PYTHONUTF8=1
cd /d "%~dp0interface"
"%ENV%\python.exe" server.py %*

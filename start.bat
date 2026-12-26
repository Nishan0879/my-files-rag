@echo off
title My Files - close this window to stop
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please double-click setup.bat first.
  pause
  exit /b 1
)
echo Starting. Your browser will open in a moment...
".venv\Scripts\python.exe" app.py
if errorlevel 1 (
  echo.
  echo It could not start. Please read the message above.
  pause
)

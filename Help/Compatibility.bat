@echo off
setlocal
title Plan Bee - Offline guide (Compatibility mode)
cd /d "%~dp0.."
echo.
echo    Plan Bee   -   Bellevue, Washington
echo.
echo    Your guide will open in your browser. No internet is needed.
echo    Please keep this window open. Press Ctrl+C here to stop.
echo    If it does not open, type http://127.0.0.1:8095 in your browser.
echo.
if exist "apps\python\windows-x64\python.exe" (
  "apps\python\windows-x64\python.exe" -I -B -X utf8 "harness\kit.py" --cpu
) else (
  python -B -X utf8 "harness\kit.py" --cpu
)
if errorlevel 1 (
  echo If the guide did not open, double-click START-HERE.html for the maps and documents.
  pause
)

@echo off
setlocal
cd /d "%~dp0.."
if not exist "dist\WhatsAppAutomation\WhatsAppAutomation.exe" (
  echo Missing EXE. Run build_windows.bat first.
  exit /b 2
)
echo Starting packaged app smoke test...
start "WhatsApp Automation Smoke Test" /wait "dist\WhatsAppAutomation\WhatsAppAutomation.exe"
if errorlevel 1 (
  echo App returned a non-zero exit code. Investigate before release.
  exit /b 1
)
echo App process exited. Confirm GUI appeared and no startup error was shown.
echo Then manually verify scan-only workflow before enabling any live sends.

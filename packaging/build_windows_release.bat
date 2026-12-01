@echo off
setlocal
cd /d "%~dp0.."

call packaging\build_windows.bat
if errorlevel 1 exit /b 1

echo [6/6] Building installer with Inno Setup 6...
where ISCC.exe >nul 2>nul
if errorlevel 1 (
  echo ERROR: Inno Setup 6 compiler ISCC.exe was not found.
  echo Install Inno Setup 6, then run this script again.
  exit /b 2
)
ISCC.exe packaging\WhatsAppAutomation.iss
if errorlevel 1 goto :error

if not exist "installer_output\WhatsAppAutomation_Setup_v0.7.1.exe" (
  echo ERROR: Installer output was not produced.
  exit /b 3
)

echo.
echo BUILD COMPLETE. This is not a substitute for clean-machine physical testing.
echo App folder: dist\WhatsAppAutomation\
echo Installer: installer_output\WhatsAppAutomation_Setup_v0.7.1.exe
exit /b 0

:error
echo Installer build failed. Do not distribute this build.
exit /b 1

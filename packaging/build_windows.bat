@echo off
setlocal
cd /d "%~dp0.."

echo [1/5] Checking Python...
py -3.11 --version
if errorlevel 1 goto :error

echo [2/5] Installing build dependencies...
py -3.11 -m pip install --upgrade pip
if errorlevel 1 goto :error
py -3.11 -m pip install -r requirements.txt -r requirements-dev.txt pyinstaller
if errorlevel 1 goto :error

echo [3/5] Running automated tests...
py -3.11 -m pytest -q
if errorlevel 1 goto :error

echo [4/5] Compiling Python files...
py -3.11 -m compileall -q main.py app core
if errorlevel 1 goto :error

echo [5/5] Building one-folder Windows application...
py -3.11 -m PyInstaller --noconfirm --clean --windowed --onedir --name WhatsAppAutomation ^
  --add-data "config\settings.json;config" ^
  --collect-all playwright ^
  --collect-submodules PySide6 ^
  main.py
if errorlevel 1 goto :error

if not exist "dist\WhatsAppAutomation\WhatsAppAutomation.exe" (
  echo ERROR: Expected EXE was not produced.
  exit /b 2
)
echo.
echo BUILD SUCCESS: dist\WhatsAppAutomation\WhatsAppAutomation.exe
echo Copy the complete dist\WhatsAppAutomation folder; do not copy the EXE alone.
echo Run packaging\verify_windows_release.bat on a clean Windows test account.
exit /b 0

:error
echo.
echo BUILD FAILED. Read the error above; do not distribute this build.
exit /b 1

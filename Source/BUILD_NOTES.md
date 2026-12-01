# Build notes — v0.7.1

- Base source: Phase 7 v0.7.0.
- Phase 7 baseline rerun in this environment: 43/43 automated tests passed.
- Python compile check: passed.
- Added GitHub Actions Windows 2022 x64 build workflow (`.github/workflows/windows-release.yml`).
- Added `packaging/build_windows_release.bat` to build the PyInstaller one-folder app and Inno Setup installer in one operation on Windows.
- Static review confirms the workflow invokes automated tests before packaging and uploads both app folder and installer output.
- This runtime is Linux: Windows workflow has not been executed here; no Windows EXE or installer is claimed as built.
- No Windows GUI/Chrome/WhatsApp live testing has been performed.
- No installation on the user's PC has been requested or performed.

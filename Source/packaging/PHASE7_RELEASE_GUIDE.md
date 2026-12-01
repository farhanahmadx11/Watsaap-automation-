# Phase 7 — Windows Packaging Preparation (v0.7.0)

## What this phase provides
- A Windows-only PyInstaller one-folder build script.
- A Windows smoke-test launcher.
- An Inno Setup installer definition for Start Menu and Desktop shortcuts.
- A frozen-app data-root fix: writable settings, database, logs, PDFs and WhatsApp browser profile are kept beside the installed EXE rather than inside PyInstaller's temporary extraction directory.

## Build environment
- Windows 10/11 x64.
- Python 3.11 x64 recommended.
- Google Chrome installed separately.
- Inno Setup 6 is required only to compile the installer.
- Internet access is required on the build machine to install Python dependencies.

## Build steps (developer / release engineer)
1. Extract the complete `WhatsApp_Automation` folder to a writable build location.
2. Run `packaging\\build_windows.bat`.
3. Confirm tests pass and inspect `dist\\WhatsAppAutomation\\`.
4. Run `packaging\\verify_windows_release.bat`; confirm the window appears without startup errors.
5. In Inno Setup 6, open `packaging\\WhatsAppAutomation.iss` and compile it.
6. Test the resulting installer on a clean Windows user account / VM before distribution.

## Important runtime-data note
This build keeps mutable application data beside the EXE. Install to a user-writable location if the account cannot write to Program Files. For a production-grade multi-user installer, move mutable data to `%LOCALAPPDATA%` before public distribution.

## Release acceptance checklist
- [ ] EXE starts on clean Windows 10/11 x64.
- [ ] No missing-DLL / missing-module / Playwright driver errors.
- [ ] Settings persist after restart.
- [ ] SQLite database persists after restart.
- [ ] Scan-only test with the supplied representative PDFs gives only Buyer Contact / Party Tel. No. recipients.
- [ ] Consignee and company numbers remain excluded.
- [ ] Chrome opens using the dedicated profile; QR login works.
- [ ] Saved/unsaved contact behavior is manually verified and ambiguous cases fail closed.
- [ ] One controlled test PDF is sent only to a consenting test number.
- [ ] Partial success, UNKNOWN recovery and duplicate protection are verified.
- [ ] File movement and collision behavior are verified.
- [ ] Installer, Start Menu shortcut, Desktop shortcut and uninstall are verified.

## What has NOT been verified in this environment
This package was prepared and tested in Linux. A Windows EXE and installer have NOT been built here. The Windows scripts and Inno Setup definition are build inputs, not evidence of a successful Windows build. No live WhatsApp account, QR login, recipient contact-directory lookup, or actual send was tested.

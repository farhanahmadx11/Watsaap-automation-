# Windows Build & Physical Test Status — v0.7.1

## Verified in the current development environment
- Source archive extracted successfully.
- Python compileall completed successfully.
- Automated suite: 43 tests passed.
- Existing Phase 7 PyInstaller/Inno Setup inputs reviewed.
- Added a Windows 2022 GitHub Actions workflow to build the x64 one-folder app and Inno Setup installer on an actual Windows runner.
- Added `packaging/build_windows_release.bat` to build both the app and installer on a Windows PC with Python 3.11 x64 and Inno Setup 6 installed.

## Not executed / not claimed
This development runtime is Linux, not Windows. Therefore it cannot truthfully confirm:
- A real Windows `.exe` was produced or launches.
- Inno Setup generated a valid installer.
- Shortcuts, install, upgrade, and uninstall behave correctly on Windows.
- Google Chrome is discovered and launched by Playwright on the target Windows setup.
- WhatsApp Business QR login, contact-save detection, or real PDF sending works against a live account.
- Antivirus/SmartScreen behavior or Windows permissions are acceptable.
- The GitHub Actions workflow completed successfully; no repository was connected/published from this environment.

## How to obtain the Windows build without installing on the user's PC
1. Put the complete source folder in a GitHub repository (the repository can be private).
2. Push the source and start the `Windows build and release artifact` workflow from the Actions tab (or push a `v*` tag).
3. Download the `WhatsAppAutomation-Windows-x64` workflow artifact.
4. Test it on a clean Windows 10/11 x64 VM or dedicated test PC before calling it release-ready.

The workflow builds artifacts; it does not perform WhatsApp live testing. Keep live sending disabled until the controlled recipient and duplicate-protection acceptance tests are completed.

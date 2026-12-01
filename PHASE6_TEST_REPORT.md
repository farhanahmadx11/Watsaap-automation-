# Phase 6 — Aggressive QA Report (v0.6.0)

## Test execution summary

- Automated tests: **41/41 passed**.
- Python compile checks: passed for all application and core modules.
- Coverage run: 73% overall across the selected `core` modules plus `app.database`.
- `app.database`: 92% statement coverage.
- `core.number_detector`: 86% statement coverage.
- `core.number_validator`: 90% statement coverage.
- `core.file_manager`: 73% statement coverage.
- `core.processing_engine`: 75% statement coverage.
- `core.pdf_reader`: 69% statement coverage.
- `core.whatsapp.sender`: 30% statement coverage; live Playwright/WhatsApp UI paths remain unverified without a real browser session.
- No ResourceWarnings or test failures in the final coverage run.

## Additional issues found and fixed

1. **SQLite connection lifecycle:** Python's built-in `sqlite3.Connection` context manager commits/rolls back but does not close the connection. `Database.connect()` now guarantees closure in `finally`. A regression test confirms the connection is closed after use.
2. **Concurrent actions:** UI now blocks scanning while sending is active and blocks sending while scanning is active.
3. **Send confirmation clarity:** before opening WhatsApp, the confirmation dialog previews pending PDF-to-number pairs (up to 20 rows plus a remaining count).
4. **Safe window close:** the app no longer closes its Qt window while a scan/send worker is still running, avoiding destruction of a live QThread.
5. **Test fixture cleanup:** the legacy SQLite migration test now closes its direct SQLite connection explicitly.

## Safety regression checks

- Recipient extraction remains limited to Buyer Contact / Party Tel. No.
- Consignee and company contacts are not fallback sources.
- All distinct valid recipient numbers are tracked independently.
- Re-scanning does not re-arm a previously SENT recipient.
- UNKNOWN / NEEDS_REVIEW are not automatically retried.
- Partial delivery remains in Review.
- Filename collisions do not overwrite existing files.
- Hash mismatch blocks file movement.
- Interrupted SENDING attempts recover to UNKNOWN.

## Environment limitations / pending physical tests

- This environment is Linux and does not have PySide6 installed, so the desktop window could not be launched or visually inspected.
- No live Windows 10/11 + Chrome + WhatsApp Business session was available. QR login, saved-contact heuristic, file attachment UI, actual outgoing confirmation, and Chrome profile persistence have not been physically verified.
- PyInstaller Windows EXE/installer build must be produced and tested on Windows during Phase 7. A Linux build cannot be represented as a verified Windows executable.

## QA conclusion

Automated QA is green for the tested paths. Phase 6 is **automated-QA complete, physical-QA pending**. Do not treat the application as release-ready until the Windows GUI, Chrome/WhatsApp workflow, and final packaged EXE are tested on a Windows machine.

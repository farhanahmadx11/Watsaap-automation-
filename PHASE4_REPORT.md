# Phase 4 completion report — v0.4.0

## Implemented
1. Safe file routing:
   - All recipient targets `SENT` → `Sent/`.
   - All targets `PROBLEM` → `Problem/`.
   - Partial success, `UNKNOWN`, or `NEEDS_REVIEW` → `Review/`.
   - No recipient / PDF read error → `Problem/`; OCR required → `Review/`.
2. SHA-256 validation before and after moves; mismatched files are not moved.
3. Collision-safe naming; existing destination files are never overwritten.
4. Crash recovery for interrupted moves, including recovery by matching SHA-256 when the file move completed before the database update.
5. Persisted `SENDING` state before each send attempt. Any `SENDING` target found at next app startup is changed to `UNKNOWN`, preventing an accidental duplicate send.
6. Startup and post-scan recovery/reconciliation.
7. Manual retry control for `PROBLEM` targets only; `UNKNOWN` and `NEEDS_REVIEW` are blocked.
8. Basic File Manager UI with recipient-wise status, file status, folder shortcuts and manual retry.
9. Phase 3 database schema migration adds file-management columns without dropping existing data.
10. Multiple valid numbers continue as separate recipient targets; multiple numbers do not force manual review by default.

## Automated verification
- Phase 3 regression suite: 18 tests pass.
- Phase 4 added coverage for file routing, partial delivery, interrupted-send recovery, explicit retry gating, filename collision, hash mismatch, interrupted file move, no-recipient/OCR routing, and Phase 3 database migration.
- Current full suite: **31 passed**.
- Python compileall: passed.
- PySide6 GUI runtime launch: not verified because PySide6 is not installed in this build environment.

## Not physically verified
- Windows 10/11 GUI layout and interaction.
- Chrome startup, WhatsApp Business QR login, saved-contact check, and real PDF sending.
- File permissions/antivirus interference and cross-volume move behavior on the user's actual Windows folders.
- Physical power-loss testing on Windows.

## Safety notes
- `SENT` is an outgoing UI confirmation, not recipient delivery/read confirmation.
- If a process stops after the send attempt begins but before the result is persisted, the target becomes `UNKNOWN`; it is not automatically retried.
- A `MOVE_ERROR` preserves the file in place where possible and records the issue for manual recovery.
- Manual retry of `PROBLEM` is guarded by a confirmation prompt. Uncertain outcomes are not eligible for this retry control.

## Release decision
**Phase 4 implementation and automated tests complete.** It is a development source package, not a Windows installer. Phase 5 UI completion, Phase 6 supervised physical testing, and Phase 7 packaging/release remain.

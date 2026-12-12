## 0.4.0 — Phase 4 File management & recovery
- Added hash-verified safe file routing to Sent / Problem / Review.
- Added no-overwrite collision handling and interrupted-move recovery.
- Added persisted SENDING state and restart recovery to UNKNOWN to prevent duplicate sends.
- Added manual retry for confirmed PROBLEM targets only.
- Added File Manager UI and Phase 3 database migrations.

# Changelog

## 0.3.0 — Phase 3 WhatsApp Web integration
- Added visible Google Chrome + Playwright persistent-profile session.
- Added QR login wait for first use/session expiry.
- Added number-based WhatsApp chat navigation (never party-name lookup).
- Added conservative saved-contact header check and exact `Party Number Not Saved` problem reason when the UI displays the phone number.
- Added PDF attachment and optional caption workflow.
- Added explicit send confirmation and per-recipient result persistence.
- Added `SENT`, `PROBLEM`, `NEEDS_REVIEW`, `UNKNOWN`, and `PARTIAL` outcome handling.
- Blocked automatic retries for uncertain outcomes.
- Fixed a duplicate-send hazard: rescanning a known PDF preserves existing recipient statuses.
- Added automated Phase 3 safety/database tests.

## 0.2.1 — Phase 2.1 PDF engine
- Strict Buyer Contact / Party Tel. No. extraction and multi-recipient persistence.


## v0.5.0 — Phase 5 UI Completion
- Added dedicated PDF Scanner, Smart Number Finder, WhatsApp Sender, and Help & Diagnostics pages.
- Added recipient-wise CSV report export.
- Added GUI controls for send delay and message/caption template.
- Added local diagnostics and active-worker button locking.
- Preserved existing Phase 2/3/4 processing, sending, and recovery logic.


## v0.6.0 — Phase 6 Automated QA
- Fixed SQLite connection lifecycle so every managed connection closes reliably.
- Prevented concurrent PDF scanning and WhatsApp sending.
- Added pending PDF/recipient preview to the send confirmation dialog.
- Prevented closing the desktop window while a worker thread is active.
- Added connection-lifecycle and UI safety regression tests.
- Automated test suite now passes 41/41; physical Windows/WhatsApp QA remains pending.

## v0.7.0 — Phase 7 Windows packaging preparation
- Added Windows PyInstaller one-folder build script with automated test gate.
- Added Inno Setup installer definition with Desktop and Start Menu shortcuts.
- Added packaged-app smoke-test script and release acceptance guide.
- Fixed frozen-app writable project root so mutable data is stored beside the executable.
- Windows EXE/installer build and physical validation remain pending; this Linux environment cannot verify them.

## v0.7.1 — Windows CI build preparation
- Added a Windows 2022 GitHub Actions workflow to run tests, build the x64 PyInstaller app, compile the Inno Setup installer, and publish build artifacts.
- Added a single Windows release build script for EXE folder + installer creation.
- Added an explicit Windows build/physical test status report to separate verified Linux checks from unexecuted Windows/live WhatsApp checks.


## v0.7.2 — WhatsApp Web send-click correction
- Corrected attachment-preview Send activation: resolve the nearest real HTML button / role=button and invoke its native click event instead of timing out on a nested icon/wrapper.
- Preserve fail-closed behavior and require an outgoing-message confirmation before marking a recipient SENT.
- Bumped Windows installer version to 0.7.2; live WhatsApp delivery still requires physical verification.

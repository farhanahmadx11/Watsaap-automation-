# WhatsApp Automation — Phase 1 + Phase 2 Source

A Windows-first desktop application foundation for processing Tally-exported PDFs and preparing controlled WhatsApp Business Web delivery.

## Current implementation

### Phase 1 — Foundation
- PySide6 desktop application shell
- Local project folders and JSON settings
- SQLite database, job/event history and schema migration
- Dashboard, Settings, History and Diagnostics pages
- Configurable WATCH_DIR and own-number exclusion list

### Phase 2 — PDF Processing Engine
- Scans PDF files in WATCH_DIR (top-level only)
- Extracts text using pypdf
- Detects likely Invoice, Credit Note and Statement documents
- Invoice/Credit Note: reads mobile numbers only from the Buyer (Bill to) column's Contact field
- Party Ledger/Statement: reads mobile numbers only from the Party Tel. No. field
- Completely ignores Consignee Contact and all company/header/footer phone numbers; no fallback search is allowed
- Extracts every distinct valid number from the allowed field as a separate recipient target
- Handles +91, 91, 0091 and 0 prefixes, separators and line-wrapped numbers
- Excludes configured own numbers
- Stores multiple eligible numbers as separate recipient delivery targets (not as ambiguous alternatives)
- Detects image-only/scanned PDFs and marks them OCR_REQUIRED
- Stores file hash, extraction status, candidate numbers and analysis history in SQLite
- Displays scan results in the desktop dashboard

**Important:** Phase 2 does not send WhatsApp messages, move original PDFs, or perform OCR. Extracted recipients are stored as separate `PENDING` delivery targets in SQLite. A `READY_FOR_REVIEW` job status means extraction found eligible target(s); it is not approval to send. WhatsApp contact-saved checks and the `Party Number Not Saved` Problem status are planned for Phase 3 and are not yet implemented.

## Recommended environment

- Windows 10/11, 64-bit
- Python 3.11 or 3.12 (64-bit)
- Google Chrome installed (not used until the WhatsApp integration phase)

## Setup for eventual local testing

1. Extract this folder to a permanent location, e.g. `D:\\WhatsApp_Automation`.
2. Install Python 3.11/3.12 (64-bit).
3. Open Command Prompt in the project folder.
4. Create and activate a virtual environment:

   ```bat
   py -3.11 -m venv .venv
   .venv\\Scripts\\activate
   ```

5. Install runtime dependencies:

   ```bat
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Launch the desktop app:

   ```bat
   python main.py
   ```

7. Place test PDFs in `WATCH_DIR`, then click **Scan PDFs**.

You do not need to install or run this now. The setup instructions are included for the later integration/testing stage.

## Run developer tests

Install `requirements-dev.txt`, then run:

```bat
python -m unittest discover -s tests -v
```

The tests cover number normalization, line-wrapped numbers, own-number exclusion, strict Buyer-column isolation, strict Party Tel. No. extraction, consignee/company exclusion, multi-recipient targets, document classification, PDF text extraction, OCR-required detection and SQLite persistence.

## Folder layout

- `WATCH_DIR/`: incoming Tally PDFs
- `Sent/`: reserved for successful files in a later phase
- `Problem/`: reserved for failed files in a later phase
- `Review/`: reserved for manual review in a later phase
- `browser_profile/`: dedicated browser session data in a later phase
- `data/automation.db`: local SQLite database
- `logs/`: application logs
- `core/`: PDF reading, classification and number detection engine
- `tests/`: automated tests for the PDF engine and database pipeline

## Safety notes

- Original PDFs are not moved or modified during Phase 2.
- Broad full-document number fallback is intentionally disabled to avoid accidentally selecting the seller/company phone number.
- A scanned PDF is not guessed from; it is marked `OCR_REQUIRED` until OCR is implemented and tested.
- Do not share `browser_profile/`; it may later contain an authenticated WhatsApp session.
- WhatsApp Web automation is not the official WhatsApp Business Platform/API. Use responsibly, respect recipient consent and platform rules, and expect web UI changes to require maintenance.
- A click on Send is not proof of delivery. Future integration must verify outcomes and mark uncertain sends for manual review rather than blindly retrying.

## Next phase

Phase 3 will build the controlled WhatsApp Web session and sending adapter behind explicit review/approval gates. OCR for scanned PDFs and broader Tally layout support will be developed and validated against representative sample files before enabling unattended sending.

### Phase 3 — WhatsApp Business Web integration
- Uses Google Chrome through Playwright with a dedicated persistent `browser_profile` (separate from personal Chrome profile).
- Opens WhatsApp Web visibly; first run/session expiry allows up to 3 minutes for QR login. The app does not read or store the QR code.
- Sends to the normalized mobile number using WhatsApp Web's phone-number chat URL; it never searches by party name.
- Sends one PDF to each distinct extracted Buyer Contact / Party Tel. No. recipient target.
- Checks the chat header before attaching. If the header visibly resolves to the phone number, the target is marked exactly `Party Number Not Saved`; ambiguous identity is held for review.
- Attaches the original PDF path; no converted/recreated copy is used.
- Uses a visible send confirmation prompt and configurable inter-send delay.
- Stores each recipient outcome separately. `UNKNOWN` and `NEEDS_REVIEW` are excluded from automatic future runs; no blind automatic retry.
- Re-scanning a previously processed PDF no longer resets existing recipient delivery states (duplicate-send safety fix).

**Important Phase 3 limitations:** WhatsApp Web is a consumer web UI, not an official supported automation API. Its DOM/selectors and contact-header presentation can change. The saved-contact check is a conservative UI heuristic, not a guaranteed WhatsApp contact-directory API; if the header cannot be identified safely, the app stops before sending. A visible outgoing message bubble is treated as an outgoing UI confirmation, not proof that the recipient received/read the PDF. `UNKNOWN` must be checked manually in WhatsApp before any manual retry. The integration has not been physically tested against a live WhatsApp Business account or on the user's Windows PC in this development environment.

### Phase 3 setup (for final installation only)
- Install Google Chrome on the target Windows PC.
- Install dependencies from `requirements.txt` (includes Playwright), then run `python -m playwright install` only if the chosen browser setup requires the Playwright-managed browser; this build targets installed Google Chrome via Playwright's `chrome` channel.
- Start the app, scan PDFs, then press **Open WhatsApp & Send Pending**. Scan the QR code in the opened Chrome window if asked.
- Keep `browser_profile` private. It contains an authenticated session and must not be shared, emailed, or included in backups sent to others.
- Only send documents to recipients who have agreed to receive them. Use the app in line with WhatsApp terms and applicable privacy/data-protection requirements.


## Phase 4 — File management & recovery (v0.4.0)

- Original PDFs are moved only after recipient outcomes are final.
- All recipients confirmed `SENT` → `Sent/`.
- All recipients `PROBLEM` → `Problem/`.
- Partial success, `UNKNOWN`, or `NEEDS_REVIEW` → `Review/`.
- `NO_RECIPIENT` / `READ_ERROR` PDFs → `Problem/`; `OCR_REQUIRED` PDFs → `Review/`.
- SHA-256 is checked before and after file movement. A mismatched or missing PDF is not replaced with another file.
- Existing filenames are never overwritten; collision-safe suffixes are added.
- A file move interrupted before its database update is recovered by matching SHA-256 in the intended folder.
- Recipient state is changed to `SENDING` before opening the send attempt. If the app restarts with a target still `SENDING`, it becomes `UNKNOWN` and is excluded from automatic sending.
- Manual retry is available only for `PROBLEM` recipients after the user confirms that no send occurred. `UNKNOWN` / `NEEDS_REVIEW` are blocked from this retry action.
- Phase 3 SQLite databases are migrated in place; existing jobs and recipient history are preserved.

### Phase 4 safety boundary
A `SENT` state means WhatsApp Web showed an outgoing message bubble; it does not prove delivery or reading by the recipient. Physical Windows/Chrome/WhatsApp validation remains a later release gate.


## Phase 5 — UI completion (v0.5.0)

The desktop navigation now contains Dashboard, PDF Scanner, Smart Number Finder, WhatsApp Sender, File Manager, History & Reports, Settings, and Help & Diagnostics. History supports recipient-wise CSV export. Settings expose the inter-recipient delay and message/caption template. Diagnostics checks local folder/database access and required package availability.

Phase 5 automated tests: 37/37 passed. The actual Qt desktop window was not physically launched in this environment because PySide6 is unavailable here; Windows visual and live WhatsApp checks remain part of Phase 6.


## Phase 6 — Aggressive QA (v0.6.0)

Automated QA: 41/41 tests passed. Coverage for selected core/database modules is 73% overall (database 92%). A connection leak discovered during QA was fixed, as were concurrent scan/send controls and safe window-close behavior. See `PHASE6_TEST_REPORT.md` for coverage and limitations.

**Release gate:** Windows GUI launch, Windows Chrome + WhatsApp Business physical test, and final Windows EXE/installer validation are still pending. This package is not yet a verified final release.

## Phase 7 — Windows packaging preparation (v0.7.0)

The `packaging/` folder now contains a Windows PyInstaller one-folder build script, an Inno Setup 6 installer definition, a packaged-app smoke-test script, and a release acceptance checklist. The frozen-app runtime now stores writable application data beside the executable. Build and installer creation must be run on Windows; this source package does not contain a verified Windows EXE or installer. See `PHASE7_REPORT.md` and `packaging/PHASE7_RELEASE_GUIDE.md`.

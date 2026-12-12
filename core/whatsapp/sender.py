"""Conservative WhatsApp Web sender.

This uses the user's dedicated persistent Chrome profile and visible WhatsApp Web UI.
It deliberately fails closed when contact identity or send outcome cannot be verified.
"""
from __future__ import annotations
import re, time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

@dataclass
class SendResult:
    status: str
    reason: str
    recipient: str

class WhatsAppSender:
    def __init__(self, profile_dir: Path, chrome_executable: str = "", timeout_ms: int = 60000,
                 gap_seconds: int = 30):
        self.profile_dir = Path(profile_dir)
        self.chrome_executable = chrome_executable.strip()
        self.timeout_ms = max(15000, int(timeout_ms))
        self.gap_seconds = max(0, int(gap_seconds))
        self._playwright = None
        self.context = None
        self.page = None

    def start(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("Playwright install nahi hai. Requirements install karne ke baad dobara try karein.") from exc
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()
        kwargs = dict(user_data_dir=str(self.profile_dir), headless=False,
                      channel="chrome",
                      viewport={"width": 1360, "height": 900},
                      args=["--disable-notifications", "--no-first-run"])
        if self.chrome_executable:
            executable = Path(self.chrome_executable)
            if not executable.is_file():
                raise RuntimeError(f"Chrome executable nahi mila: {executable}")
            kwargs["executable_path"] = str(executable)
        self.context = self._playwright.chromium.launch_persistent_context(**kwargs)
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.page.set_default_timeout(self.timeout_ms)
        self.page.goto("https://web.whatsapp.com/", wait_until="domcontentloaded")
        # Give the user time to scan the QR on first use or after session expiry.
        # The dedicated profile retains the session for later runs.
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if self._authenticated():
                return self
            self.page.wait_for_timeout(1000)
        raise RuntimeError("WhatsApp Web login verify nahi hua. Chrome window me QR scan karke dobara Send button dabayein.")

    def _authenticated(self) -> bool:
        if not self.page: return False
        selectors = ['[data-testid="chat-list"]', '#pane-side', '[data-testid="conversation-panel-wrapper"]']
        return any(self.page.locator(s).count() > 0 for s in selectors)

    def _header_title(self) -> str:
        selectors = ['header [title]', '[data-testid="conversation-info-header-chat-title"]',
                     'header span[dir="auto"]']
        for selector in selectors:
            loc = self.page.locator(selector)
            for i in range(min(loc.count(), 5)):
                try:
                    value = loc.nth(i).get_attribute("title") or loc.nth(i).inner_text(timeout=1500)
                    if value and value.strip(): return value.strip()
                except Exception:
                    continue
        return ""

    @staticmethod
    def _looks_like_number(text: str, recipient: str) -> bool:
        digits = re.sub(r"\D", "", text or "")
        return bool(digits and (digits.endswith(recipient[-10:]) or recipient[-10:] in digits))

    def send_pdf(self, recipient: str, pdf_path: Path, message: str = "") -> SendResult:
        recipient = re.sub(r"\D", "", recipient)
        if len(recipient) == 10 and recipient[0] in "6789":
            recipient = "91" + recipient
        pdf_path = Path(pdf_path)
        if len(recipient) != 12 or not recipient.startswith("91"):
            return SendResult("PROBLEM", "Invalid normalized Indian WhatsApp number.", recipient)
        if not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
            return SendResult("PROBLEM", "PDF file missing or invalid.", recipient)
        if not self._authenticated():
            return SendResult("NEEDS_REVIEW", "WhatsApp Web login not verified. QR scan/login required.", recipient)
        try:
            self.page.goto(f"https://web.whatsapp.com/send/?phone={recipient}", wait_until="domcontentloaded")
            self.page.wait_for_timeout(3500)
            # Chat composer must exist before interpreting the header.
            composer = self.page.locator('[data-testid="conversation-compose-box-input"], footer [contenteditable="true"]').last
            composer.wait_for(state="visible", timeout=self.timeout_ms)
            title = self._header_title()
            if not title:
                return SendResult("NEEDS_REVIEW", "Chat header identity could not be verified; no file sent.", recipient)
            if self._looks_like_number(title, recipient):
                return SendResult("PROBLEM", "Party Number Not Saved", recipient)
            # A visible, non-number contact title is the conservative UI signal for a saved contact.
            outgoing = self.page.locator('[data-testid="msg-container"], .message-out')
            before_outgoing_count = outgoing.count()
            file_inputs = self.page.locator('input[type="file"]')
            if file_inputs.count() == 0:
                return SendResult("NEEDS_REVIEW", "WhatsApp attachment control not found; no file sent.", recipient)
            file_inputs.last.set_input_files(str(pdf_path.resolve()))
            self.page.wait_for_timeout(1800)
            caption_note = ""
            if message:
                # Caption is optional. WhatsApp Web changes this editor's DOM frequently.
                # A missing caption editor must never block sending the attached PDF.
                caption = self.page.locator(
                    '[data-testid="media-caption-input-container"] [contenteditable="true"], '
                    '[data-testid="caption-input"], '
                    'div[contenteditable="true"][data-tab]'
                ).last
                try:
                    if caption.count() > 0 and caption.is_visible():
                        caption.fill(message, timeout=3000)
                    else:
                        caption_note = " Caption skipped because WhatsApp did not expose a recognized caption field."
                except Exception:
                    caption_note = " Caption skipped because its editor was unavailable."
            send_button = self.page.locator(
                '[data-testid="send"], '
                'button[aria-label*="Send"], '
                'button[aria-label*="send"], '
                'button[title*="Send"], '
                'button[title*="send"]'
            ).last
            send_button.wait_for(state="visible", timeout=self.timeout_ms)
            if not send_button.is_enabled():
                return SendResult("NEEDS_REVIEW", "WhatsApp Send button is visible but disabled; PDF was not sent.", recipient)
            send_button.click()
            # A click is only an attempt. Wait for a new outgoing bubble before marking SENT.
            deadline = time.monotonic() + 15
            confirmed = False
            while time.monotonic() < deadline:
                try:
                    if outgoing.count() > before_outgoing_count:
                        confirmed = True
                        break
                except Exception:
                    pass
                self.page.wait_for_timeout(500)
            if confirmed:
                return SendResult("SENT", "WhatsApp Web displayed a new outgoing message after attachment send." + caption_note, recipient)
            return SendResult("UNKNOWN", "Send was attempted but WhatsApp did not expose a reliable outgoing-message confirmation. Do not retry automatically." + caption_note, recipient)
        except Exception as exc:
            # If upload/send may have started, classify as UNKNOWN to prevent duplicates.
            text = str(exc).splitlines()[0][:240]
            return SendResult("UNKNOWN", f"WhatsApp state uncertain; automatic retry blocked. {text}", recipient)

    def close(self):
        try:
            if self.context: self.context.close()
        finally:
            self.context = None
            if self._playwright:
                self._playwright.stop(); self._playwright = None

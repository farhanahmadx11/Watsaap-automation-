from pathlib import Path
from PySide6.QtCore import QThread, Signal
from core.whatsapp.sender import WhatsAppSender
from core.file_manager import FileManager


class SendWorker(QThread):
    progress = Signal(str)
    target_done = Signal(int, str, str)
    completed = Signal(int, int)
    failed = Signal(str)

    def __init__(self, project_root, settings, database, parent=None):
        super().__init__(parent)
        self.project_root = Path(project_root)
        self.settings = settings
        self.database = database

    def run(self):
        sender = None
        sent = 0
        issues = 0
        file_manager = FileManager(self.project_root, self.database)
        try:
            browser = self.settings.get("browser", {})
            sending = self.settings.get("sending", {})
            profile = Path(browser.get("profile_dir", "browser_profile"))
            if not profile.is_absolute():
                profile = self.project_root / profile
            sender = WhatsAppSender(
                profile,
                browser.get("chrome_executable", ""),
                gap_seconds=sending.get("gap_seconds", 30)
            ).start()
            pending = self.database.pending_delivery_targets()
            if not pending:
                self.progress.emit("Koi pending recipient nahi mila. Pehle PDF scan karein.")
            for index, target in enumerate(pending):
                # Persist SENDING before any browser interaction. A crash from here
                # onward is recovered as UNKNOWN, never silently re-sent.
                if not self.database.mark_recipient_sending(target["id"]):
                    continue
                path = Path(target["file_path"])
                self.progress.emit(
                    f"{index + 1}/{len(pending)} · {target['file_name']} → {target['recipient_number']}"
                )
                result = sender.send_pdf(
                    target["recipient_number"],
                    path,
                    self.settings.get("message_template", "")
                )
                self.database.update_recipient_status(target["id"], result.status, result.reason)
                self.target_done.emit(target["id"], result.status, result.reason)
                if result.status == "SENT":
                    sent += 1
                else:
                    issues += 1
                state, detail = file_manager.reconcile_job(
                    self.database.get_job_with_targets(target["id"])[0]["id"]
                )
                if state not in ("WAITING",):
                    self.progress.emit(f"File status: {state} · {detail}")
                if index < len(pending) - 1 and result.status == "SENT":
                    self.sleep(max(0, int(sending.get("gap_seconds", 30))))
            # Reconcile all terminal jobs as a final recovery pass.
            file_manager.reconcile_all()
            self.completed.emit(sent, issues)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if sender:
                sender.close()

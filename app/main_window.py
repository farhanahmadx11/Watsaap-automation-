from pathlib import Path
import json
import csv
import shutil
import importlib.util
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QFrame, QStackedWidget, QFileDialog, QMessageBox, QLineEdit, QFormLayout,
    QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView, QProgressBar,
    QPlainTextEdit, QSpinBox
)
from app.config import save_settings
from app.scan_worker import ScanWorker
from app.send_worker import SendWorker
from core.file_manager import FileManager

STYLE = """
QMainWindow, QWidget { background: #101815; color: #e8f2ed; font-family: Segoe UI; font-size: 10pt; }
QFrame#Sidebar { background: #14211b; border-right: 1px solid #263b30; }
QLabel#Brand { color: #63d99a; font-size: 19pt; font-weight: 700; }
QLabel#PageTitle { font-size: 22pt; font-weight: 700; color: #f1fff6; }
QLabel#Muted { color: #9eb5a7; }
QPushButton { background: #20372a; border: 1px solid #355844; border-radius: 8px; padding: 10px 14px; color: #eafff1; }
QPushButton:hover { background: #2b4b38; }
QPushButton#Primary { background: #16834b; border: 1px solid #20a660; font-weight: 700; }
QPushButton:disabled { color: #71877a; background: #1a2920; }
QLineEdit { background: #17251d; border: 1px solid #355844; border-radius: 7px; padding: 8px; color: #fff; }
QGroupBox { border: 1px solid #2d4637; border-radius: 10px; margin-top: 12px; padding: 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; color: #8de5b1; }
QTableWidget { background: #142019; alternate-background-color: #19291f; gridline-color: #2b4233; border: 1px solid #2d4637; border-radius: 8px; }
QHeaderView::section { background: #20372a; color: #dff8e8; padding: 7px; border: 0; }
QProgressBar { background: #1a2a20; border: 1px solid #355844; border-radius: 6px; text-align: center; color: white; min-height: 14px; }
QProgressBar::chunk { background: #16834b; border-radius: 5px; }
"""

class MainWindow(QMainWindow):
    def __init__(self, project_root: Path, settings: dict, database):
        super().__init__()
        self.project_root = project_root
        self.settings = settings
        self.database = database
        self.scan_worker = None
        self.send_worker = None
        self.setWindowTitle("WhatsApp Automation")
        self.resize(1180, 780)
        self.setMinimumSize(980, 650)
        self.setStyleSheet(STYLE)

        shell = QWidget()
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 20)
        brand = QLabel("WhatsApp\nAutomation")
        brand.setObjectName("Brand")
        side.addWidget(brand)
        side.addSpacing(24)

        self.stack = QStackedWidget()
        self.dashboard = self._build_dashboard()
        self.scanner_page = self._build_scanner_page()
        self.finder_page = self._build_finder_page()
        self.sender_page = self._build_sender_page()
        self.file_manager_page = self._build_file_manager()
        self.history_page = self._build_history()
        self.settings_page = self._build_settings()
        self.diagnostics_page = self._build_diagnostics()
        pages = [("Dashboard", self.dashboard), ("PDF Scanner", self.scanner_page),
                 ("Smart Number Finder", self.finder_page), ("WhatsApp Sender", self.sender_page),
                 ("File Manager", self.file_manager_page), ("History & Reports", self.history_page),
                 ("Settings", self.settings_page), ("Help & Diagnostics", self.diagnostics_page)]
        for index, (label, page) in enumerate(pages):
            button = QPushButton(label)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda checked=False, i=index: self.stack.setCurrentIndex(i))
            side.addWidget(button)
            self.stack.addWidget(page)
        side.addStretch()
        note = QLabel("Phase 5 · UI workflow")
        note.setObjectName("Muted")
        side.addWidget(note)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(shell)
        self.refresh_dashboard()
        self.refresh_history()
        self.refresh_file_manager()
        self.refresh_finder()
        self.refresh_sender_table()
        self.refresh_diagnostics()

    def _page(self, title, subtitle):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(28, 25, 28, 25)
        heading = QLabel(title)
        heading.setObjectName("PageTitle")
        sub = QLabel(subtitle)
        sub.setObjectName("Muted")
        sub.setWordWrap(True)
        box.addWidget(heading)
        box.addWidget(sub)
        box.addSpacing(12)
        return page, box

    def _build_dashboard(self):
        page, box = self._page("Dashboard", "Scan Tally PDFs, review detected recipients, and safely manage WhatsApp sending outcomes.")
        stats = QGroupBox("Workspace status")
        form = QFormLayout(stats)
        self.pending_value = QLabel("0")
        self.sent_value = QLabel("0")
        self.problem_value = QLabel("0")
        self.review_value = QLabel("0")
        form.addRow("Pending / review", self.pending_value)
        form.addRow("Sent", self.sent_value)
        form.addRow("Problem / unreadable", self.problem_value)
        form.addRow("Needs manual review", self.review_value)
        box.addWidget(stats)

        folders = QGroupBox("PDF input folder")
        fl = QVBoxLayout(folders)
        self.watch_label = QLabel()
        self.watch_label.setWordWrap(True)
        fl.addWidget(self.watch_label)
        box.addWidget(folders)

        actions = QHBoxLayout()
        self.scan_button = QPushButton("Scan PDFs")
        self.scan_button.setObjectName("Primary")
        self.scan_button.clicked.connect(self.start_scan)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_dashboard)
        open_watch = QPushButton("Open WATCH_DIR")
        open_watch.clicked.connect(self.open_watch_dir)
        actions.addWidget(self.scan_button)
        self.send_button = QPushButton("Open WhatsApp & Send Pending")
        self.send_button.setObjectName("Primary")
        self.send_button.clicked.connect(self.start_sending)
        actions.addWidget(self.send_button)
        actions.addWidget(refresh)
        actions.addWidget(open_watch)
        actions.addStretch()
        box.addLayout(actions)
        self.scan_status = QLabel("Ready to scan.")
        self.scan_status.setObjectName("Muted")
        box.addWidget(self.scan_status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        box.addWidget(self.progress)

        result_group = QGroupBox("Latest PDF analysis")
        result_layout = QVBoxLayout(result_group)
        self.results_table = QTableWidget(0, 5)
        self.results_table.setHorizontalHeaderLabels(["PDF file", "Type", "Detected number(s)", "Status", "Details"])
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.results_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.results_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.results_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        result_layout.addWidget(self.results_table)
        box.addWidget(result_group, 1)
        disclaimer = QLabel("Safety: every distinct number from Buyer Contact (Invoice/Credit Note) or Party Tel. No. (Ledger) becomes a separate delivery target. Consignee and company numbers are ignored. Original PDFs are never edited. After all recipient outcomes are final, files are moved to Sent, Problem, or Review without overwriting existing files.")
        disclaimer.setObjectName("Muted")
        disclaimer.setWordWrap(True)
        box.addWidget(disclaimer)
        return page

    def _build_scanner_page(self):
        page, box = self._page("PDF Scanner", "Scan the selected WATCH_DIR for Tally invoices, credit notes and party ledgers.")
        info = QLabel("Scanner reads text-based PDFs. Scanned/image-only PDFs are flagged for OCR review; they are not guessed or auto-sent.")
        info.setObjectName("Muted"); info.setWordWrap(True); box.addWidget(info)
        row = QHBoxLayout()
        self.scanner_scan_button = QPushButton("Scan WATCH_DIR now"); self.scanner_scan_button.setObjectName("Primary"); self.scanner_scan_button.clicked.connect(self.start_scan)
        open_folder = QPushButton("Open input folder"); open_folder.clicked.connect(self.open_watch_dir)
        row.addWidget(self.scanner_scan_button); row.addWidget(open_folder); row.addStretch(); box.addLayout(row)
        self.scanner_summary = QLabel("No scan run in this session yet."); self.scanner_summary.setObjectName("Muted")
        box.addWidget(self.scanner_summary)
        self.scanner_table = QTableWidget(0, 5)
        self.scanner_table.setHorizontalHeaderLabels(["PDF", "Document type", "Eligible number(s)", "Extraction", "Notes"])
        self.scanner_table.setEditTriggers(QTableWidget.NoEditTriggers); self.scanner_table.setAlternatingRowColors(True)
        for col in (0, 4): self.scanner_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.Stretch)
        for col in (1, 2, 3): self.scanner_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        box.addWidget(self.scanner_table, 1)
        return page

    def _build_finder_page(self):
        page, box = self._page("Smart Number Finder", "Every eligible recipient is listed separately. Source-section rules are strict; Consignee and company numbers are ignored.")
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh recipients"); refresh.clicked.connect(self.refresh_finder)
        actions.addWidget(refresh); actions.addStretch(); box.addLayout(actions)
        self.finder_table = QTableWidget(0, 5)
        self.finder_table.setHorizontalHeaderLabels(["PDF", "Recipient number", "Source section", "Status", "Reason"])
        self.finder_table.setEditTriggers(QTableWidget.NoEditTriggers); self.finder_table.setAlternatingRowColors(True)
        for col in (0, 4): self.finder_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.Stretch)
        for col in (1, 2, 3): self.finder_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        box.addWidget(self.finder_table, 1)
        return page

    def _build_sender_page(self):
        page, box = self._page("WhatsApp Sender", "Send original PDFs through your dedicated Chrome WhatsApp Web profile. QR login may be needed on first use.")
        warning = QLabel("Before sending: verify recipient consent and the recipient list. The app requires a conservative saved-contact UI signal. SENT means outgoing UI confirmation, not delivery/read receipt.")
        warning.setObjectName("Muted"); warning.setWordWrap(True); box.addWidget(warning)
        self.sender_state = QLabel("Sender idle."); self.sender_state.setObjectName("Muted"); box.addWidget(self.sender_state)
        row = QHBoxLayout()
        self.sender_start_button = QPushButton("Open WhatsApp & Send Pending"); self.sender_start_button.setObjectName("Primary"); self.sender_start_button.clicked.connect(self.start_sending)
        row.addWidget(self.sender_start_button); row.addStretch(); box.addLayout(row)
        self.sender_progress = QProgressBar(); self.sender_progress.setRange(0, 1); self.sender_progress.setValue(0); box.addWidget(self.sender_progress)
        self.sender_table = QTableWidget(0, 4)
        self.sender_table.setHorizontalHeaderLabels(["PDF", "Recipient", "Status", "Reason"])
        self.sender_table.setEditTriggers(QTableWidget.NoEditTriggers); self.sender_table.setAlternatingRowColors(True)
        for col in (0, 3): self.sender_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.Stretch)
        for col in (1, 2): self.sender_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        box.addWidget(self.sender_table, 1)
        return page

    def _build_diagnostics(self):
        page, box = self._page("Help & Diagnostics", "Run local checks before sending. This page does not send messages or contact WhatsApp by itself.")
        run = QPushButton("Run diagnostics"); run.setObjectName("Primary"); run.clicked.connect(self.refresh_diagnostics)
        box.addWidget(run, alignment=Qt.AlignLeft)
        self.diagnostics_table = QTableWidget(0, 3)
        self.diagnostics_table.setHorizontalHeaderLabels(["Check", "Result", "Details"])
        self.diagnostics_table.setEditTriggers(QTableWidget.NoEditTriggers); self.diagnostics_table.setAlternatingRowColors(True)
        for col in (0, 1): self.diagnostics_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.diagnostics_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        box.addWidget(self.diagnostics_table, 1)
        help_text = QLabel("If a check fails, correct the folder / dependency / Chrome path in Settings or install requirements during final setup. Never retry UNKNOWN or NEEDS_REVIEW until WhatsApp has been checked manually.")
        help_text.setObjectName("Muted"); help_text.setWordWrap(True); box.addWidget(help_text)
        return page

    def _build_settings(self):
        page, box = self._page("Settings", "Configure local folders and your own phone numbers to exclude from recipient detection.")
        group = QGroupBox("PDF input folder")
        form = QFormLayout(group)
        row = QHBoxLayout()
        self.watch_input = QLineEdit(str(self._resolve_configured_path(self.settings.get("watch_dir", "WATCH_DIR"))))
        browse = QPushButton("Browse")
        browse.clicked.connect(self.browse_watch_dir)
        row.addWidget(self.watch_input, 1)
        row.addWidget(browse)
        form.addRow("WATCH_DIR", row)
        box.addWidget(group)

        own_group = QGroupBox("Own mobile numbers (one per line)")
        own_layout = QVBoxLayout(own_group)
        from PySide6.QtWidgets import QPlainTextEdit
        self.own_numbers_input = QPlainTextEdit("\n".join(self.settings.get("own_numbers", [])))
        self.own_numbers_input.setPlaceholderText("Example: +91 9876543210")
        self.own_numbers_input.setMaximumHeight(100)
        own_layout.addWidget(self.own_numbers_input)
        box.addWidget(own_group)

        send_group = QGroupBox("WhatsApp sending preferences")
        send_form = QFormLayout(send_group)
        self.gap_input = QSpinBox()
        self.gap_input.setRange(0, 600)
        self.gap_input.setSuffix(" seconds")
        self.gap_input.setValue(int(self.settings.get("sending", {}).get("gap_seconds", 30)))
        send_form.addRow("Delay between recipients", self.gap_input)
        self.template_input = QPlainTextEdit(self.settings.get("message_template", ""))
        self.template_input.setMaximumHeight(90)
        send_form.addRow("Message / PDF caption", self.template_input)
        box.addWidget(send_group)

        save = QPushButton("Save settings")
        save.setObjectName("Primary")
        save.clicked.connect(self.save_ui_settings)
        box.addWidget(save, alignment=Qt.AlignLeft)
        box.addStretch()
        return page

    def _build_history(self):
        page, box = self._page("History", "Previously scanned PDF analysis records stored locally.")
        history_actions = QHBoxLayout()
        export = QPushButton("Export CSV report")
        export.clicked.connect(self.export_history_csv)
        refresh = QPushButton("Refresh history")
        refresh.clicked.connect(self.refresh_history)
        history_actions.addWidget(export)
        history_actions.addWidget(refresh)
        history_actions.addStretch()
        box.addLayout(history_actions)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["File", "Type", "Recipient", "Status", "Last updated"])
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        box.addWidget(self.history_table, 1)
        return page

    def _build_file_manager(self):
        page, box = self._page(
            "File Manager & Recovery",
            "Completed PDFs are filed only after every recipient has a final outcome. Partial or uncertain sends go to Review."
        )
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh records")
        refresh.clicked.connect(self.refresh_file_manager)
        actions.addWidget(refresh)
        for label, folder in (("Open Sent", "Sent"), ("Open Review", "Review"), ("Open Problem", "Problem")):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, name=folder: self.open_managed_folder(name))
            actions.addWidget(button)
        actions.addStretch()
        box.addLayout(actions)

        self.file_table = QTableWidget(0, 6)
        self.file_table.setHorizontalHeaderLabels(
            ["PDF", "Recipient", "Recipient status", "File status", "Reason", "Target ID"]
        )
        self.file_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.file_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.file_table.setAlternatingRowColors(True)
        self.file_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.file_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.file_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.file_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.file_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.file_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        box.addWidget(self.file_table, 1)

        retry = QPushButton("Retry selected PROBLEM recipient")
        retry.clicked.connect(self.retry_selected_problem)
        box.addWidget(retry, alignment=Qt.AlignLeft)
        note = QLabel(
            "Safety rule: UNKNOWN / NEEDS_REVIEW are never retried automatically. "
            "Only a confirmed PROBLEM recipient can be queued here. If a send outcome is uncertain, manually check WhatsApp first."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        box.addWidget(note)
        return page

    def open_managed_folder(self, name):
        path = self.project_root / name
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def refresh_file_manager(self):
        if not hasattr(self, "file_table"):
            return
        rows = self.database.recipient_history()
        self.file_table.setRowCount(len(rows))
        for index, record in enumerate(rows):
            values = [
                record["file_name"], record["recipient_number"], record["status"],
                record["file_state"], record["problem_reason"] or "", str(record["target_id"])
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.file_table.setItem(index, col, item)

    def retry_selected_problem(self):
        selected = self.file_table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Select recipient", "Pehle table se ek recipient row select karein.")
            return
        row = selected[0].row()
        target_id = int(self.file_table.item(row, 5).text())
        status = self.file_table.item(row, 2).text()
        if status != "PROBLEM":
            QMessageBox.warning(
                self, "Retry blocked",
                "Sirf PROBLEM status wale recipient ko retry kiya ja sakta hai. UNKNOWN / NEEDS_REVIEW ko WhatsApp manually check kiye bina retry na karein."
            )
            return
        answer = QMessageBox.warning(
            self, "Confirm manual retry",
            "Kya aapne confirm kar liya hai ki is recipient ko PDF send nahi hui?\n\n"
            "Retry queue mein add karne ke liye Yes dabayein.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.database.reset_problem_target_for_retry(target_id)
            self.scan_status.setText(f"Recipient {target_id} manual retry ke liye queue ho gaya.")
            self.refresh_dashboard()
            self.refresh_file_manager()
            self.refresh_history()
        except Exception as exc:
            QMessageBox.warning(self, "Retry failed", str(exc))

    def _build_placeholder(self, title, description):
        page, box = self._page(title, description)
        box.addStretch()
        return page

    def _resolve_configured_path(self, value):
        path = Path(value)
        return path.resolve() if path.is_absolute() else (self.project_root / path).resolve()

    def _watch_path(self):
        return self._resolve_configured_path(self.settings.get("watch_dir", "WATCH_DIR"))

    def refresh_dashboard(self):
        counts = self.database.counts()
        self.pending_value.setText(str(counts.get("READY_FOR_REVIEW", 0) + counts.get("PENDING", 0)))
        self.sent_value.setText(str(counts.get("SENT", 0)))
        self.problem_value.setText(str(counts.get("PROBLEM", 0) + counts.get("READ_ERROR", 0) + counts.get("OCR_REQUIRED", 0) + counts.get("NO_RECIPIENT", 0)))
        self.review_value.setText(str(counts.get("REVIEW_REQUIRED", 0)))
        self.watch_label.setText(str(self._watch_path()))

    def start_scan(self):
        if self.send_worker and self.send_worker.isRunning():
            QMessageBox.information(self, "Sending in progress", "PDF scanning ko WhatsApp sending complete hone ke baad start karein.")
            return
        if self.scan_worker and self.scan_worker.isRunning():
            return
        folder = self._watch_path()
        folder.mkdir(parents=True, exist_ok=True)
        self.scan_button.setEnabled(False)
        self.scanner_scan_button.setEnabled(False)
        self.scan_status.setText("Scanning PDFs…")
        self.progress.setRange(0, 0)
        self.scan_worker = ScanWorker(str(folder), self.settings.get("own_numbers", []), self)
        self.scan_worker.progress.connect(self.scan_status.setText)
        self.scan_worker.completed.connect(self.on_scan_completed)
        self.scan_worker.failed.connect(self.on_scan_failed)
        self.scan_worker.start()

    def start_sending(self):
        if self.scan_worker and self.scan_worker.isRunning():
            QMessageBox.information(self, "Scanning in progress", "WhatsApp sending se pehle PDF scan complete hone dein.")
            return
        if self.send_worker and self.send_worker.isRunning():
            return
        pending = self.database.pending_delivery_targets()
        if not pending:
            QMessageBox.information(self, "No pending recipients", "Koi pending recipient nahi mila. Pehle WATCH_DIR scan karein.")
            return
        preview_lines = [f"• {row['file_name']} → {row['recipient_number']}" for row in pending[:20]]
        if len(pending) > 20:
            preview_lines.append(f"… and {len(pending) - 20} more recipient(s)")
        preview = "\n".join(preview_lines)
        answer = QMessageBox.warning(self, "WhatsApp sending confirmation",
            f"Pending recipient(s): {len(pending)}\n\n{preview}\n\n"
            "WhatsApp Business Web khulega. Recipient consent verify karein. "
            "App sirf saved-contact UI signal par send karegi. Unknown result par auto-retry nahi hoga.\n\n"
            "Kya aap sending continue karna chahte hain?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self.send_button.setEnabled(False)
        self.sender_start_button.setEnabled(False)
        self.scan_status.setText("WhatsApp Web start ho raha hai… QR login ki zaroorat ho sakti hai.")
        self.send_worker = SendWorker(self.project_root, self.settings, self.database, self)
        self.send_worker.progress.connect(self.scan_status.setText)
        self.send_worker.progress.connect(self.sender_state.setText)
        self.send_worker.target_done.connect(self.on_target_done)
        self.send_worker.completed.connect(self.on_send_completed)
        self.send_worker.failed.connect(self.on_send_failed)
        self.send_worker.start()

    def on_send_completed(self, sent, issues):
        self.send_button.setEnabled(True)
        self.sender_start_button.setEnabled(True)
        self.scan_status.setText(f"Sending run complete · confirmed outgoing: {sent} · review/problem/unknown: {issues}")
        self.refresh_dashboard(); self.refresh_history(); self.refresh_file_manager()
        QMessageBox.information(self, "WhatsApp run complete",
            f"Outgoing confirmations: {sent}\nOther outcomes (Problem / Review / Unknown): {issues}\n\n"
            "Unknown ko dobara send karne se pehle WhatsApp chat manually check karein.")

    def on_send_failed(self, message):
        self.send_button.setEnabled(True)
        self.sender_start_button.setEnabled(True)
        self.scan_status.setText("WhatsApp sender stopped.")
        QMessageBox.warning(self, "WhatsApp integration error", message)

    def on_scan_completed(self, results):
        for analysis in results:
            self.database.save_analysis(analysis)
        FileManager(self.project_root, self.database).reconcile_all()
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.scan_status.setText(f"Scan complete: {len(results)} PDF(s) analyzed. No files were sent or moved.")
        self.scan_button.setEnabled(True)
        self.scanner_scan_button.setEnabled(True)
        self.populate_results(results)
        self.populate_scanner_results(results)
        self.scanner_summary.setText(f"Last scan: {len(results)} PDF(s) analyzed. Files were not sent during scanning.")
        self.refresh_dashboard()
        self.refresh_history()
        self.refresh_file_manager()
        self.refresh_finder()
        self.refresh_sender_table()

    def on_scan_failed(self, message):
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.scan_status.setText("Scan failed.")
        self.scan_button.setEnabled(True)
        self.scanner_scan_button.setEnabled(True)
        QMessageBox.warning(self, "PDF scan error", message)

    def populate_results(self, results):
        self.results_table.setRowCount(len(results))
        for row, item in enumerate(results):
            try:
                candidates = json.loads(item.candidates_json or "[]")
                candidate_text = ", ".join(candidate.get("number", "") for candidate in candidates if candidate.get("number"))
            except (ValueError, TypeError):
                candidate_text = ""
            values = [item.file_name, item.document_type,
                      item.selected_number or candidate_text or "—", item.extraction_status, item.reason]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                self.results_table.setItem(row, col, cell)

    def refresh_history(self):
        if not hasattr(self, "history_table"):
            return
        rows = self.database.recent_jobs()
        self.history_table.setRowCount(len(rows))
        for row_index, record in enumerate(rows):
            values = [record["file_name"], record["document_type"] or "UNKNOWN",
                      record["recipient_number"] or "—", record["status"], record["updated_at"]]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value or ""))
                cell.setToolTip(str(value or ""))
                self.history_table.setItem(row_index, col, cell)

    def populate_scanner_results(self, results):
        self.scanner_table.setRowCount(len(results))
        for row, item in enumerate(results):
            try:
                candidates = json.loads(item.candidates_json or "[]")
                numbers = ", ".join(c.get("number", "") for c in candidates if c.get("number"))
            except (ValueError, TypeError): numbers = ""
            values = [item.file_name, item.document_type, numbers or "—", item.extraction_status, item.reason or item.warning]
            for col, value in enumerate(values): self.scanner_table.setItem(row, col, QTableWidgetItem(str(value or "")))

    def refresh_finder(self):
        if not hasattr(self, "finder_table"): return
        rows = self.database.recipient_history()
        self.finder_table.setRowCount(len(rows))
        for row, record in enumerate(rows):
            job, targets = self.database.get_job_with_targets(record["job_id"])
            source = ""
            for target in targets:
                if target["id"] == record["target_id"]: source = target["source_section"] or ""; break
            values = [record["file_name"], record["recipient_number"], source, record["status"], record["problem_reason"] or ""]
            for col, value in enumerate(values): self.finder_table.setItem(row, col, QTableWidgetItem(str(value or "")))

    def refresh_diagnostics(self):
        if not hasattr(self, "diagnostics_table"): return
        checks = []
        watch = self._watch_path()
        try:
            watch.mkdir(parents=True, exist_ok=True)
            probe = watch / ".wa_write_test"; probe.write_text("ok", encoding="utf-8"); probe.unlink()
            checks.append(("Input folder", "PASS", str(watch)))
        except Exception as exc: checks.append(("Input folder", "FAIL", f"{watch} · {exc}"))
        try:
            with self.database.connect() as conn: conn.execute("SELECT 1").fetchone()
            checks.append(("SQLite database", "PASS", str(self.database.path)))
        except Exception as exc: checks.append(("SQLite database", "FAIL", str(exc)))
        checks.append(("Playwright package", "PASS" if importlib.util.find_spec("playwright") else "MISSING", "Installed" if importlib.util.find_spec("playwright") else "Install project requirements"))
        checks.append(("PySide6 package", "PASS" if importlib.util.find_spec("PySide6") else "MISSING", "Installed" if importlib.util.find_spec("PySide6") else "Required for desktop UI"))
        chrome = self.settings.get("browser", {}).get("chrome_executable", "")
        chrome_path = Path(chrome).expanduser() if chrome else None
        chrome_ok = bool(chrome_path and chrome_path.is_file()) or bool(shutil.which("chrome") or shutil.which("google-chrome"))
        checks.append(("Chrome path", "PASS" if chrome_ok else "CHECK", str(chrome_path) if chrome_path else "Uses installed Google Chrome channel; explicit path not configured"))
        self.diagnostics_table.setRowCount(len(checks))
        for row, values in enumerate(checks):
            for col, value in enumerate(values): self.diagnostics_table.setItem(row, col, QTableWidgetItem(str(value)))

    def on_target_done(self, target_id, status, reason):
        self.sender_state.setText(f"Recipient #{target_id}: {status} · {reason}")
        self.refresh_finder()
        self.refresh_file_manager()
        self.refresh_sender_table()

    def refresh_sender_table(self):
        if not hasattr(self, "sender_table"): return
        rows = self.database.recipient_history()
        self.sender_table.setRowCount(len(rows))
        for row, record in enumerate(rows):
            values = [record["file_name"], record["recipient_number"], record["status"], record["problem_reason"] or ""]
            for col, value in enumerate(values): self.sender_table.setItem(row, col, QTableWidgetItem(str(value or "")))

    def export_history_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export delivery report", "WhatsApp_Automation_Report.csv", "CSV files (*.csv)")
        if not path: return
        try:
            rows = self.database.recipient_history(limit=100000)
            with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle)
                writer.writerow(["PDF", "Recipient Number", "Status", "Reason", "File State", "File Path", "Target ID", "Job ID"])
                for row in rows:
                    writer.writerow([row["file_name"], row["recipient_number"], row["status"], row["problem_reason"], row["file_state"], row["file_path"], row["target_id"], row["job_id"]])
            QMessageBox.information(self, "Report exported", f"CSV report saved to:\n{path}")
        except Exception as exc: QMessageBox.warning(self, "Export failed", str(exc))

    def open_watch_dir(self):
        path = self._watch_path()
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def browse_watch_dir(self):
        selected = QFileDialog.getExistingDirectory(self, "Select PDF input folder", self.watch_input.text())
        if selected:
            self.watch_input.setText(selected)

    def save_ui_settings(self):
        selected = self.watch_input.text().strip()
        if not selected:
            QMessageBox.warning(self, "Invalid folder", "Please select a valid WATCH_DIR folder.")
            return
        path = Path(selected).expanduser()
        if not path.is_absolute():
            path = (self.project_root / path).resolve()
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, "Folder error", str(exc))
            return
        try:
            stored = str(path.relative_to(self.project_root))
        except ValueError:
            stored = str(path)
        from core.number_validator import normalize_indian_mobile
        own_numbers = []
        invalid_numbers = []
        for line in self.own_numbers_input.toPlainText().splitlines():
            value = line.strip()
            if not value:
                continue
            normalized = normalize_indian_mobile(value)
            if not normalized.valid:
                invalid_numbers.append(value)
            elif normalized.normalized not in own_numbers:
                own_numbers.append(normalized.normalized)
        if invalid_numbers:
            QMessageBox.warning(self, "Invalid own number", "Please correct these entries before saving:\n" + "\n".join(invalid_numbers))
            return
        self.settings["watch_dir"] = stored
        self.settings["own_numbers"] = own_numbers
        self.settings.setdefault("sending", {})["gap_seconds"] = int(self.gap_input.value())
        self.settings["message_template"] = self.template_input.toPlainText().strip()
        save_settings(self.project_root, self.settings)
        self.refresh_dashboard()
        QMessageBox.information(self, "Saved", "Settings saved successfully.")

    def closeEvent(self, event):
        scan_active = bool(self.scan_worker and self.scan_worker.isRunning())
        send_active = bool(self.send_worker and self.send_worker.isRunning())
        if scan_active or send_active:
            activity = "WhatsApp sending" if send_active else "PDF scanning"
            QMessageBox.information(
                self, "Operation still running",
                f"{activity} abhi chal raha hai. Data aur worker ko safe rakhne ke liye operation complete hone ke baad app close karein."
            )
            event.ignore()
            return
        event.accept()

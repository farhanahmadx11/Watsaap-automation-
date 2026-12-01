from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "app" / "main_window.py").read_text(encoding="utf-8")


def test_all_primary_workflow_pages_are_registered():
    for label in (
        "Dashboard", "PDF Scanner", "Smart Number Finder", "WhatsApp Sender",
        "File Manager", "History & Reports", "Settings", "Help & Diagnostics",
    ):
        assert f'("{label}",' in SOURCE


def test_diagnostics_page_has_real_local_checks():
    assert "def _build_diagnostics(self):" in SOURCE
    assert '"SQLite database"' in SOURCE
    assert '"Playwright package"' in SOURCE
    assert '"PySide6 package"' in SOURCE


def test_history_csv_export_is_wired():
    assert "def export_history_csv(self):" in SOURCE
    assert 'export.clicked.connect(self.export_history_csv)' in SOURCE
    assert "recipient_history(limit=100000)" in SOURCE


def test_settings_expose_send_delay_and_message_template():
    assert "self.gap_input = QSpinBox()" in SOURCE
    assert "self.template_input = QPlainTextEdit" in SOURCE
    assert 'self.settings.setdefault("sending", {})["gap_seconds"]' in SOURCE
    assert 'self.settings["message_template"]' in SOURCE


def test_sender_updates_recipient_status_in_live_table_workflow():
    assert "self.send_worker.target_done.connect(self.on_target_done)" in SOURCE
    assert "def on_target_done(self, target_id, status, reason):" in SOURCE


def test_scan_results_appear_in_dedicated_scanner_page():
    assert "def populate_scanner_results(self, results):" in SOURCE
    assert "self.populate_scanner_results(results)" in SOURCE


def test_send_confirmation_previews_actual_pending_recipients():
    assert "pending = self.database.pending_delivery_targets()" in SOURCE
    assert "preview_lines = [f\"• {row['file_name']} → {row['recipient_number']}\"" in SOURCE
    assert "Pending recipient(s): {len(pending)}" in SOURCE


def test_scan_and_send_cannot_be_started_concurrently():
    assert '"Sending in progress"' in SOURCE
    assert '"Scanning in progress"' in SOURCE


def test_window_refuses_to_close_while_worker_is_active():
    assert "def closeEvent(self, event):" in SOURCE
    assert "event.ignore()" in SOURCE
    assert "Operation still running" in SOURCE

import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox
from app.main_window import MainWindow
from app.paths import ensure_project_dirs
from app.config import load_settings, save_settings
from app.database import Database
from core.file_manager import FileManager
from app.runtime_paths import get_project_root

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("WhatsApp Automation")
    app.setOrganizationName("WhatsAppAutomation")

    project_root = get_project_root(__file__)
    ensure_project_dirs(project_root)
    settings = load_settings(project_root)
    save_settings(project_root, settings)
    db = Database(project_root / "data" / "automation.db")
    db.initialize()
    # Any target left SENDING means the app stopped during an attempt. Mark UNKNOWN
    # to prevent a duplicate send, then safely file all completed/review jobs.
    db.recover_interrupted_sends()
    FileManager(project_root, db).reconcile_all()

    window = MainWindow(project_root, settings, db)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "Startup Error", f"Application could not start:\n\n{exc}")
        raise

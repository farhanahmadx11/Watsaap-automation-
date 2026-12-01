from PySide6.QtCore import QThread, Signal
from core.processing_engine import scan_pdf_folder

class ScanWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, folder, own_numbers, parent=None):
        super().__init__(parent)
        self.folder = folder
        self.own_numbers = own_numbers

    def run(self):
        try:
            self.progress.emit("Reading PDFs and checking party sections…")
            results = scan_pdf_folder(self.folder, self.own_numbers)
            self.completed.emit(results)
        except Exception as exc:
            self.failed.emit(str(exc))

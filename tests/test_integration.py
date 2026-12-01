import tempfile
import unittest
from pathlib import Path
from reportlab.pdfgen import canvas
from core.processing_engine import analyze_pdf
from app.database import Database

class PipelineIntegrationTests(unittest.TestCase):
    def test_text_pdf_analysis_and_db_persistence(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            pdf_path = base / "sample_invoice.pdf"
            c = canvas.Canvas(str(pdf_path))
            lines = [
                "ABC SUPPLIERS",
                "Company Phone: 9123456789",
                "TAX INVOICE",
                "Buyer (Bill to)                                                   Consignee (Ship to)",
                "Sample Retail Store                                               Sample Retail Store",
                "Contact :                       +91 98765 43210                        Contact :                       9988776655",
                "Invoice No. INV-001"
            ]
            y = 800
            for line in lines:
                c.drawString(50, y, line)
                y -= 24
            c.save()

            result = analyze_pdf(pdf_path, own_numbers=["9123456789"])
            self.assertEqual(result.document_type, "INVOICE")
            self.assertEqual(result.extraction_status, "READY_FOR_REVIEW")
            self.assertEqual(result.selected_number, "9876543210")
            self.assertGreater(result.page_count, 0)

            db = Database(base / "data" / "test.db")
            db.initialize()
            first_id = db.save_analysis(result)
            second_id = db.save_analysis(result)
            self.assertEqual(first_id, second_id)
            counts = db.counts()
            self.assertEqual(counts.get("READY_FOR_REVIEW"), 1)
            self.assertEqual(len(db.recent_jobs()), 1)
            targets = db.recipient_targets(first_id)
            self.assertEqual([row["recipient_number"] for row in targets], ["9876543210"])

    def test_blank_pdf_marked_ocr_required(self):
        from pypdf import PdfWriter
        with tempfile.TemporaryDirectory() as temp:
            pdf_path = Path(temp) / "scan.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=300, height=300)
            with pdf_path.open("wb") as f:
                writer.write(f)
            result = analyze_pdf(pdf_path)
            self.assertEqual(result.extraction_status, "OCR_REQUIRED")
            self.assertIn("OCR", result.warning)

if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from app.database import Database
from core.whatsapp.sender import WhatsAppSender

class Phase3DatabaseTests(unittest.TestCase):
    def test_rescan_does_not_reset_sent_recipient(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / 'db.sqlite'); db.initialize()
            analysis = SimpleNamespace(file_name='a.pdf', file_path=str(Path(td)/'a.pdf'),
                file_hash='hash-a', selected_number='9336688410', document_type='INVOICE',
                extraction_status='READY_FOR_REVIEW', reason='ok', document_confidence=.99,
                page_count=1, candidates_json='[{"number":"9336688410","source_section":"BUYER CONTACT"}]', warning='')
            job_id = db.save_analysis(analysis)
            target = db.recipient_targets(job_id)[0]
            db.update_recipient_status(target['id'], 'SENT', 'outgoing bubble seen')
            db.save_analysis(analysis)
            self.assertEqual(db.recipient_targets(job_id)[0]['status'], 'SENT')
            self.assertEqual(len(db.pending_delivery_targets()), 0)

    def test_unknown_and_review_targets_are_not_auto_retried(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / 'db.sqlite'); db.initialize()
            analysis = SimpleNamespace(file_name='a.pdf', file_path=str(Path(td)/'a.pdf'),
                file_hash='hash-b', selected_number=None, document_type='CREDIT_NOTE',
                extraction_status='READY_FOR_REVIEW', reason='two', document_confidence=.99,
                page_count=1, candidates_json='[{"number":"7275800145"},{"number":"9452996072"}]', warning='')
            job_id = db.save_analysis(analysis)
            targets = db.recipient_targets(job_id)
            db.update_recipient_status(targets[0]['id'], 'UNKNOWN', 'uncertain')
            db.update_recipient_status(targets[1]['id'], 'NEEDS_REVIEW', 'review')
            self.assertEqual(len(db.pending_delivery_targets()), 0)

class SenderValidationTests(unittest.TestCase):
    def test_indian_ten_digit_number_normalized_for_url(self):
        # Validate the normalization branch without opening a browser.
        sender = WhatsAppSender(Path('profile'))
        self.assertEqual(sender._looks_like_number('+91 9336688410', '919336688410'), True)

    def test_invalid_target_is_rejected_before_browser_access(self):
        sender = WhatsAppSender(Path('profile'))
        result = sender.send_pdf('12345', Path('missing.pdf'))
        self.assertEqual(result.status, 'PROBLEM')
        self.assertIn('Invalid', result.reason)

if __name__ == '__main__':
    unittest.main()

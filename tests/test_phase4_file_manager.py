import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.database import Database
from core.file_manager import FileManager, sha256_file


def analysis_for(path, digest, numbers):
    import json
    return SimpleNamespace(
        file_name=path.name, file_path=str(path), file_hash=digest,
        selected_number=numbers[0] if len(numbers) == 1 else None,
        document_type="INVOICE", extraction_status="READY_FOR_REVIEW",
        reason="test", document_confidence=.99, page_count=1,
        candidates_json=json.dumps([
            {"number": n, "source_section": "BUYER CONTACT"} for n in numbers
        ]), warning=""
    )


class Phase4FileManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name in ("Sent", "Problem", "Review", "WATCH_DIR"):
            (self.root / name).mkdir()
        self.db = Database(self.root / "data" / "test.sqlite")
        self.db.initialize()
        self.manager = FileManager(self.root, self.db)

    def tearDown(self):
        self.temp.cleanup()

    def make_job(self, name="bill.pdf", numbers=("9336688410", "9452996072")):
        path = self.root / "WATCH_DIR" / name
        path.write_bytes(b"%PDF-1.4 test payload")
        job_id = self.db.save_analysis(analysis_for(path, sha256_file(path), list(numbers)))
        return job_id, path

    def test_all_confirmed_sent_moves_original_to_sent(self):
        job_id, source = self.make_job()
        targets = self.db.recipient_targets(job_id)
        for target in targets:
            self.db.mark_recipient_sending(target["id"])
            self.db.update_recipient_status(target["id"], "SENT", "confirmed")
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "SENT")
        self.assertFalse(source.exists())
        self.assertTrue(Path(destination).is_file())
        self.assertEqual(sha256_file(Path(destination)), self.db.job_file_records(job_id)[0]["file_hash"])

    def test_partial_success_moves_to_review(self):
        job_id, _ = self.make_job()
        targets = self.db.recipient_targets(job_id)
        self.db.mark_recipient_sending(targets[0]["id"])
        self.db.update_recipient_status(targets[0]["id"], "SENT", "ok")
        self.db.mark_recipient_sending(targets[1]["id"])
        self.db.update_recipient_status(targets[1]["id"], "PROBLEM", "blocked")
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "REVIEW")
        self.assertTrue(Path(destination).parent.samefile(self.root / "Review"))

    def test_all_problem_moves_to_problem(self):
        job_id, _ = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "PROBLEM", "not sent")
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "PROBLEM")
        self.assertTrue(Path(destination).parent.samefile(self.root / "Problem"))

    def test_unknown_is_never_auto_retried_and_moves_to_review(self):
        job_id, _ = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        recovered = self.db.recover_interrupted_sends()
        self.assertEqual(recovered, 1)
        self.assertEqual(self.db.recipient_targets(job_id)[0]["status"], "UNKNOWN")
        self.assertEqual(len(self.db.pending_delivery_targets()), 0)
        state, _ = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "REVIEW")

    def test_rescan_preserves_sent_job_aggregate_status(self):
        job_id, source = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "SENT", "confirmed")
        # Re-analyze the same source/hash, as if the PDF was scanned again.
        self.db.save_analysis(analysis_for(source, sha256_file(source), ["9336688410"]))
        self.assertEqual(self.db.job_file_records(job_id)[0]["status"], "SENT")
        self.assertEqual(self.db.recipient_targets(job_id)[0]["status"], "SENT")

    def test_problem_retry_requires_explicit_reset(self):
        job_id, _ = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "PROBLEM", "not sent")
        self.db.reset_problem_target_for_retry(target["id"])
        self.assertEqual(self.db.recipient_targets(job_id)[0]["status"], "PENDING")
        self.assertEqual(len(self.db.pending_delivery_targets()), 1)

    def test_unknown_cannot_be_retried_by_problem_retry_action(self):
        job_id, _ = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "UNKNOWN", "uncertain")
        with self.assertRaises(ValueError):
            self.db.reset_problem_target_for_retry(target["id"])

    def test_filename_collision_never_overwrites(self):
        job_id, source = self.make_job(numbers=("9336688410",))
        (self.root / "Sent" / source.name).write_bytes(b"existing different file")
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "SENT", "ok")
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "SENT")
        self.assertTrue(Path(destination).name.startswith("bill (1)"))
        self.assertEqual((self.root / "Sent" / "bill.pdf").read_bytes(), b"existing different file")

    def test_no_recipient_pdf_is_filed_to_problem(self):
        from types import SimpleNamespace
        path = self.root / "WATCH_DIR" / "no_party.pdf"
        path.write_bytes(b"%PDF no recipient")
        digest = sha256_file(path)
        result = SimpleNamespace(
            file_name=path.name, file_path=str(path), file_hash=digest,
            selected_number=None, document_type="UNKNOWN",
            extraction_status="NO_RECIPIENT", reason="no party contact",
            document_confidence=0, page_count=1, candidates_json="[]", warning=""
        )
        job_id = self.db.save_analysis(result)
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "PROBLEM")
        self.assertTrue(Path(destination).parent.samefile(self.root / "Problem"))

    def test_ocr_required_pdf_is_filed_to_review(self):
        from types import SimpleNamespace
        path = self.root / "WATCH_DIR" / "scan.pdf"
        path.write_bytes(b"%PDF scanned")
        digest = sha256_file(path)
        result = SimpleNamespace(
            file_name=path.name, file_path=str(path), file_hash=digest,
            selected_number=None, document_type="UNKNOWN",
            extraction_status="OCR_REQUIRED", reason="OCR required",
            document_confidence=0, page_count=1, candidates_json="[]", warning="OCR"
        )
        job_id = self.db.save_analysis(result)
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "REVIEW")
        self.assertTrue(Path(destination).parent.samefile(self.root / "Review"))

    def test_recovers_move_completed_before_database_update(self):
        job_id, source = self.make_job(numbers=("9336688410",))
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "SENT", "ok")
        moved = self.root / "Sent" / source.name
        source.rename(moved)  # simulate power loss after file move, before DB update
        state, destination = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "SENT")
        self.assertEqual(Path(destination), moved)
        self.assertTrue(moved.is_file())

    def test_phase3_database_schema_migrates_without_losing_jobs(self):
        import sqlite3
        from contextlib import closing
        legacy = self.root / "legacy.sqlite"
        with closing(sqlite3.connect(legacy)) as conn:
            conn.executescript("""
                CREATE TABLE jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_name TEXT NOT NULL, file_path TEXT NOT NULL, file_hash TEXT,
                    recipient_number TEXT, document_type TEXT, status TEXT NOT NULL DEFAULT 'PENDING',
                    error_reason TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(file_hash, recipient_number)
                );
                CREATE TABLE events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER,
                    event_type TEXT NOT NULL, details TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE recipient_targets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL,
                    recipient_number TEXT NOT NULL, source_section TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING', problem_reason TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(job_id, recipient_number)
                );
                INSERT INTO jobs(file_name,file_path,file_hash,status) VALUES('old.pdf','/tmp/old.pdf','oldhash','SENT');
            """)
            conn.commit()
        migrated = Database(legacy)
        migrated.initialize()
        record = migrated.job_file_records()[0]
        self.assertEqual(record["file_state"], "IN_WATCH")
        self.assertEqual(record["original_path"], "/tmp/old.pdf")
        self.assertEqual(record["status"], "SENT")

    def test_hash_mismatch_blocks_move(self):
        job_id, source = self.make_job(numbers=("9336688410",))
        source.write_bytes(b"tampered payload")
        target = self.db.recipient_targets(job_id)[0]
        self.db.mark_recipient_sending(target["id"])
        self.db.update_recipient_status(target["id"], "SENT", "ok")
        state, _ = self.manager.reconcile_job(job_id)
        self.assertEqual(state, "MOVE_ERROR")
        self.assertTrue(source.exists())


if __name__ == "__main__":
    unittest.main()

class DatabaseConnectionLifecycleTests(unittest.TestCase):
    def test_database_context_closes_sqlite_connection(self):
        temp = tempfile.TemporaryDirectory()
        try:
            db = Database(Path(temp.name) / "lifecycle.sqlite")
            db.initialize()
            connection = None
            with db.connect() as connection:
                connection.execute("SELECT 1").fetchone()
            with self.assertRaises(Exception):
                connection.execute("SELECT 1")
        finally:
            temp.cleanup()

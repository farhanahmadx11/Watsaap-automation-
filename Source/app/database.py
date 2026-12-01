import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT,
    recipient_number TEXT,
    document_type TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING',
    error_reason TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(file_hash, recipient_number)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,
    event_type TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(job_id) REFERENCES jobs(id)
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at);
CREATE TABLE IF NOT EXISTS recipient_targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    recipient_number TEXT NOT NULL,
    source_section TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    problem_reason TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, recipient_number),
    FOREIGN KEY(job_id) REFERENCES jobs(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_recipient_targets_status ON recipient_targets(status);
"""

class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self):
        """Yield a configured SQLite connection and always close it.

        sqlite3.Connection's built-in context manager commits/rolls back but does
        not close the connection. Wrapping it here prevents connection leaks in
        the many `with self.connect()` call sites.
        """
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            existing = {row["name"] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            migrations = {
                "document_confidence": "REAL DEFAULT 0",
                "page_count": "INTEGER DEFAULT 0",
                "candidates_json": "TEXT DEFAULT '[]'",
                "warning": "TEXT DEFAULT ''",
                "original_path": "TEXT",
                "managed_path": "TEXT",
                "file_state": "TEXT NOT NULL DEFAULT 'IN_WATCH'",
                "file_error": "TEXT DEFAULT ''"
            }
            for column, definition in migrations.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {column} {definition}")
            conn.execute("UPDATE jobs SET original_path=file_path WHERE original_path IS NULL OR original_path=''")

    def save_analysis(self, analysis):
        with self.connect() as conn:
            row = conn.execute("SELECT id FROM jobs WHERE file_hash = ? ORDER BY id DESC LIMIT 1", (analysis.file_hash,)).fetchone()
            values = (analysis.file_name, analysis.file_path, analysis.file_hash,
                      analysis.selected_number, analysis.document_type, analysis.extraction_status,
                      analysis.reason, analysis.document_confidence, analysis.page_count,
                      analysis.candidates_json, analysis.warning)
            if row:
                job_id = row["id"]
                conn.execute("""UPDATE jobs SET file_name=?, file_path=?, file_hash=?, recipient_number=?,
                    document_type=?, status=?, error_reason=?, document_confidence=?, page_count=?,
                    candidates_json=?, warning=?, original_path=COALESCE(original_path, ?),
                    updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    values[:11] + (analysis.file_path, job_id))
            else:
                cursor = conn.execute("""INSERT INTO jobs
                    (file_name,file_path,file_hash,recipient_number,document_type,status,error_reason,
                     document_confidence,page_count,candidates_json,warning,original_path)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", values + (analysis.file_path,))
                job_id = cursor.lastrowid
            # Insert newly discovered targets without resetting existing delivery states.
            # Re-scanning a previously sent PDF must never re-arm it for duplicate sending.
            try:
                candidates = __import__("json").loads(analysis.candidates_json or "[]")
            except (ValueError, TypeError):
                candidates = []
            for candidate in candidates:
                number = candidate.get("number")
                if number:
                    conn.execute("""INSERT OR IGNORE INTO recipient_targets
                        (job_id, recipient_number, source_section, status)
                        VALUES (?,?,?,'PENDING')""",
                        (job_id, number, candidate.get("source_section", candidate.get("section", ""))))
            target_count = conn.execute(
                "SELECT COUNT(*) FROM recipient_targets WHERE job_id=?", (job_id,)
            ).fetchone()[0]
            if target_count and row:
                existing_states = [item["status"] for item in conn.execute(
                    "SELECT status FROM recipient_targets WHERE job_id=?", (job_id,)
                )]
                if any(state != "PENDING" for state in existing_states):
                    # Re-scans must reflect persisted delivery outcomes, not reset
                    # an already processed job back to its PDF extraction status.
                    self._refresh_job_status(conn, job_id, analysis.reason)
            conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                         (job_id, "PDF_ANALYZED", analysis.reason))
            return job_id

    def recent_jobs(self, limit=250):
        with self.connect() as conn:
            return conn.execute("""SELECT file_name, document_type, recipient_number, status,
                error_reason, updated_at FROM jobs ORDER BY updated_at DESC, id DESC LIMIT ?""",
                (limit,)).fetchall()

    def recipient_targets(self, job_id=None):
        with self.connect() as conn:
            if job_id is None:
                return conn.execute("SELECT * FROM recipient_targets ORDER BY id").fetchall()
            return conn.execute("SELECT * FROM recipient_targets WHERE job_id=? ORDER BY id", (job_id,)).fetchall()

    def counts(self):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM jobs GROUP BY status"
            ).fetchall()
            target_rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM recipient_targets GROUP BY status"
            ).fetchall()
        result = {row["status"]: row["total"] for row in rows}
        result["RECIPIENT_TARGETS"] = {row["status"]: row["total"] for row in target_rows}
        return result

    def pending_delivery_targets(self, limit=500):
        with self.connect() as conn:
            return conn.execute("""SELECT rt.id, rt.recipient_number, rt.status, j.file_path, j.file_name
                FROM recipient_targets rt JOIN jobs j ON j.id=rt.job_id
                WHERE rt.status='PENDING'
                ORDER BY j.created_at, j.id, rt.id LIMIT ?""", (limit,)).fetchall()

    def mark_recipient_sending(self, target_id):
        with self.connect() as conn:
            row = conn.execute("SELECT job_id,status FROM recipient_targets WHERE id=?", (target_id,)).fetchone()
            if not row:
                raise KeyError(f"Recipient target not found: {target_id}")
            if row["status"] != "PENDING":
                return False
            conn.execute("""UPDATE recipient_targets SET status='SENDING', problem_reason='',
                updated_at=CURRENT_TIMESTAMP WHERE id=?""", (target_id,))
            conn.execute("UPDATE jobs SET status='SENDING', updated_at=CURRENT_TIMESTAMP WHERE id=?", (row["job_id"],))
            conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                         (row["job_id"], "WHATSAPP_SENDING", f"target_id={target_id}"))
            return True

    def recover_interrupted_sends(self):
        recovered = 0
        with self.connect() as conn:
            rows = conn.execute("SELECT id,job_id FROM recipient_targets WHERE status='SENDING'").fetchall()
            for row in rows:
                reason = "App restart detected an interrupted send attempt. Check WhatsApp manually before any retry."
                conn.execute("""UPDATE recipient_targets SET status='UNKNOWN', problem_reason=?,
                    updated_at=CURRENT_TIMESTAMP WHERE id=?""", (reason, row["id"]))
                conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                             (row["job_id"], "RECOVERY_UNKNOWN", f"target_id={row['id']}; {reason}"))
                recovered += 1
            job_ids = {row["job_id"] for row in rows}
            for job_id in job_ids:
                self._refresh_job_status(conn, job_id, "Interrupted send recovered; manual review required.")
        return recovered

    @staticmethod
    def _refresh_job_status(conn, job_id, reason=""):
        statuses = [r["status"] for r in conn.execute(
            "SELECT status FROM recipient_targets WHERE job_id=?", (job_id,))]
        if not statuses:
            return
        if all(x == "SENT" for x in statuses): state = "SENT"
        elif any(x == "SENDING" for x in statuses): state = "SENDING"
        elif any(x in ("UNKNOWN", "NEEDS_REVIEW") for x in statuses): state = "REVIEW_REQUIRED"
        elif any(x == "SENT" for x in statuses): state = "PARTIAL"
        elif all(x == "PROBLEM" for x in statuses): state = "PROBLEM"
        else: state = "PENDING"
        conn.execute("UPDATE jobs SET status=?, error_reason=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                     (state, reason, job_id))

    def job_file_records(self, job_id=None):
        with self.connect() as conn:
            if job_id is None:
                return conn.execute("SELECT * FROM jobs ORDER BY id").fetchall()
            return conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchall()

    def get_job_with_targets(self, job_id):
        with self.connect() as conn:
            job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            targets = conn.execute("SELECT * FROM recipient_targets WHERE job_id=? ORDER BY id", (job_id,)).fetchall()
            return job, targets

    def update_file_management(self, job_id, file_path, managed_path, file_state, file_error=""):
        with self.connect() as conn:
            conn.execute("""UPDATE jobs SET file_path=?, managed_path=?, file_state=?, file_error=?,
                updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (str(file_path), str(managed_path) if managed_path else None, file_state, file_error, job_id))
            conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                         (job_id, "FILE_"+file_state, file_error or str(managed_path or file_path)))

    def recipient_history(self, limit=1000):
        with self.connect() as conn:
            return conn.execute("""SELECT rt.id AS target_id, rt.recipient_number, rt.status,
                rt.problem_reason, j.id AS job_id, j.file_name, j.file_path, j.file_state
                FROM recipient_targets rt JOIN jobs j ON j.id=rt.job_id
                ORDER BY rt.updated_at DESC, rt.id DESC LIMIT ?""", (limit,)).fetchall()

    def reset_problem_target_for_retry(self, target_id):
        with self.connect() as conn:
            row = conn.execute("SELECT job_id,status FROM recipient_targets WHERE id=?", (target_id,)).fetchone()
            if not row:
                raise KeyError(f"Recipient target not found: {target_id}")
            if row["status"] != "PROBLEM":
                raise ValueError("Only confirmed PROBLEM targets can be reset automatically. UNKNOWN/NEEDS_REVIEW require manual WhatsApp verification.")
            conn.execute("""UPDATE recipient_targets SET status='PENDING', problem_reason='Manual retry approved',
                updated_at=CURRENT_TIMESTAMP WHERE id=?""", (target_id,))
            conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                         (row["job_id"], "MANUAL_RETRY_QUEUED", f"target_id={target_id}"))
            self._refresh_job_status(conn, row["job_id"], "Manual retry queued.")
            return row["job_id"]

    def update_recipient_status(self, target_id, status, reason=''):
        allowed = {'SENT','PROBLEM','NEEDS_REVIEW','UNKNOWN','PENDING','SENDING'}
        if status not in allowed:
            raise ValueError(f'Unsupported delivery status: {status}')
        with self.connect() as conn:
            row = conn.execute('SELECT job_id FROM recipient_targets WHERE id=?', (target_id,)).fetchone()
            if not row:
                raise KeyError(f'Recipient target not found: {target_id}')
            conn.execute("UPDATE recipient_targets SET status=?, problem_reason=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                         (status, reason, target_id))
            conn.execute("INSERT INTO events(job_id,event_type,details) VALUES(?,?,?)",
                         (row['job_id'], 'WHATSAPP_'+status, f'target_id={target_id}; {reason}'))
            self._refresh_job_status(conn, row['job_id'], reason)

import sqlite3
import json
import uuid
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, List
from app.core.config import settings

class SQLiteQueue:
    def __init__(self, db_path: str = settings.QUEUE_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            conn.execute('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    retries INTEGER DEFAULT 0,
                    max_retries INTEGER DEFAULT 3,
                    error TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    started_at TIMESTAMP,
                    completed_at TIMESTAMP
                )
            ''')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_jobs_type ON jobs(job_type)')
            conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_hash ON jobs(payload_hash)')

    def enqueue(self, job_type: str, payload: Dict[str, Any]) -> str:
        job_id = str(uuid.uuid4())
        payload_json = json.dumps(payload, sort_keys=True)
        payload_hash = hashlib.sha256(payload_json.encode()).hexdigest()
        with sqlite3.connect(self.db_path) as conn:
            try:
                conn.execute(
                    'INSERT INTO jobs (id, job_type, payload, payload_hash) VALUES (?, ?, ?, ?)',
                    (job_id, job_type, payload_json, payload_hash)
                )
                return job_id
            except sqlite3.IntegrityError:
                cursor = conn.execute('SELECT id FROM jobs WHERE payload_hash = ?', (payload_hash,))
                row = cursor.fetchone()
                if row:
                    return row[0]
                return job_id

    def dequeue(self, job_type: str) -> Optional[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                'SELECT * FROM jobs WHERE job_type = ? AND status = "pending" ORDER BY created_at LIMIT 1',
                (job_type,)
            )
            job = cursor.fetchone()
            if job:
                conn.execute(
                    'UPDATE jobs SET status = ?, started_at = CURRENT_TIMESTAMP WHERE id = ?',
                    ('processing', job['id'])
                )
                return dict(job)
            return None

    def complete(self, job_id: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                'UPDATE jobs SET status = ?, completed_at = CURRENT_TIMESTAMP WHERE id = ?',
                ('completed', job_id)
            )

    def fail(self, job_id: str, error: str, retry: bool = True):
        with sqlite3.connect(self.db_path) as conn:
            job = conn.execute('SELECT retries, max_retries FROM jobs WHERE id = ?', (job_id,)).fetchone()
            if job and retry and job[0] < job[1]:
                conn.execute(
                    'UPDATE jobs SET status = ?, retries = retries + 1, error = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                    ('pending', error, job_id)
                )
            else:
                conn.execute(
                    'UPDATE jobs SET status = ?, error = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                    ('failed', error, job_id)
                )

    def get_status(self, job_id: str) -> Optional[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,))
            job = cursor.fetchone()
            return dict(job) if job else None

    def get_dlq(self, limit: int = 50) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                'SELECT * FROM jobs WHERE status = "failed" ORDER BY updated_at DESC LIMIT ?',
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def retry_dlq(self, job_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            result = conn.execute(
                'UPDATE jobs SET status = "pending", retries = 0, error = NULL WHERE id = ?',
                (job_id,)
            )
            return result.rowcount > 0

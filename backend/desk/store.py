"""Append-only, local run storage. No SQL or paths come from feed text."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class RunStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, body TEXT NOT NULL)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, run: dict):
        encoded = json.dumps(run, ensure_ascii=False, allow_nan=False, sort_keys=True)
        with self.connect() as db:
            db.execute("INSERT INTO runs (id, body) VALUES (?, ?)", (run["id"], encoded))

    def get(self, run_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT body FROM runs WHERE id = ?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None

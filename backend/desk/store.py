"""Append-only, local run storage. No SQL or paths come from feed text."""
import json
import sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path


class RunStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS commitments (run_id TEXT PRIMARY KEY, body TEXT NOT NULL)")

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

    def recent(self, limit=30, *, mode=None):
        with self.connect() as db:
            rows = db.execute("SELECT body FROM runs WHERE (? IS NULL OR json_extract(body, '$.mode') = ?) ORDER BY rowid DESC LIMIT ?", (mode, mode, limit)).fetchall()
        result = []
        for row in rows:
            run = json.loads(row[0])
            result.append({"id": run["id"], "company": run["company"], "mode": run["mode"],
                           "created_at": run["created_at"], "parent_run_id": run.get("parent_run_id"),
                           "probability": run["forecast"]["probability"], "target": run["forecast"]["target"],
                           "security_status": run["security"]["status"]})
        return result

    def commit_forecast(self, run):
        record = {"run_id": run["id"], "company": run["company"], "mode": run["mode"],
                  "committed_at": datetime.now(timezone.utc).isoformat(),
                  "as_of": run["prices"][-1].get("date", run["prices"][-1]["session"]),
                  "forecast": {k: run["forecast"][k] for k in ("target", "probability", "horizon")},
                  "dataset_hash": run["dataset_hash"], "outcome": None}
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO commitments (run_id, body) VALUES (?, ?)",
                       (run["id"], json.dumps(record, allow_nan=False)))
            row = db.execute("SELECT body FROM commitments WHERE run_id=?", (run["id"],)).fetchone()
        return json.loads(row[0])

    def commitments(self, *, mode=None):
        with self.connect() as db:
            rows = db.execute("SELECT body FROM commitments WHERE (? IS NULL OR json_extract(body, '$.mode') = ?) ORDER BY rowid DESC LIMIT 100", (mode, mode)).fetchall()
        return [json.loads(row[0]) for row in rows]

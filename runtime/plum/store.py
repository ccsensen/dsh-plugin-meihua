"""One local database per trusted host profile. No database paths in tool arguments."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .meihua import MeihuaError


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


@contextmanager
def open_store(profile):
    default = Path.home() / ".local" / "share" / "dsh-plugin-meihua"
    root = Path(os.getenv("MEIHUA_DATA_DIR") or default).expanduser()
    home = root / sha256(profile.encode()).hexdigest()
    home.mkdir(mode=0o700, exist_ok=True, parents=True)
    database = sqlite3.connect(home / "history.sqlite3", timeout=25)
    try:
        database.executescript("""
            CREATE TABLE IF NOT EXISTS charts (
                id TEXT PRIMARY KEY, message TEXT NOT NULL, bucket TEXT,
                matter TEXT NOT NULL, scope TEXT NOT NULL, payload TEXT NOT NULL,
                timing TEXT NOT NULL, quotes TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS by_bucket ON charts(bucket);
            CREATE INDEX IF NOT EXISTS by_message ON charts(message);
            CREATE INDEX IF NOT EXISTS by_matter ON charts(matter);
            CREATE UNIQUE INDEX IF NOT EXISTS one_general
                ON charts(message) WHERE scope='life_general';
            CREATE TABLE IF NOT EXISTS snapshots (
                id TEXT PRIMARY KEY, payload TEXT NOT NULL
            );
        """)
        # Sequence allocation, calculation, storage and the initial view are atomic.
        with database:
            database.execute("BEGIN IMMEDIATE")
            yield Store(database)
    finally:
        database.close()


class Store:
    def __init__(self, db):
        self.db = db

    def charts(self, field, key):
        if field not in {"message", "bucket", "id"}:
            raise ValueError("Invalid chart selector")
        rows = self.db.execute(f"SELECT payload FROM charts WHERE {field}=? ORDER BY rowid", (key,))
        return [json.loads(row[0]) for row in rows]

    def by_message(self, params):
        rows = self.charts("message", params.get("message_id"))
        if params.get("cast_id"):
            rows = [row for row in rows if row["cast_id"] == params["cast_id"]]
        if not rows:
            raise MeihuaError("未找到对应原盘，请核对本地账号及两个编号。", "CHART_NOT_FOUND")
        return rows

    def previous(self, matter):
        row = self.db.execute(
            "SELECT timing,quotes FROM charts WHERE matter=? ORDER BY rowid DESC LIMIT 1",
            (matter,)).fetchone()
        return tuple(map(json.loads, row)) if row else (None, [])

    def context(self, cast_id):
        scope, timing, quotes = self.db.execute(
            "SELECT scope,timing,quotes FROM charts WHERE id=?", (cast_id,)).fetchone()
        return scope, json.loads(timing), json.loads(quotes)

    def add(self, data, matter, scope, timing, quotes):
        bucket = data["input"]["hour_bucket"] if data["input"]["method"] == "time" else None
        self.db.execute("INSERT INTO charts VALUES (?,?,?,?,?,?,?,?)",
                        (data["cast_id"], data["message_id"], bucket, matter, scope,
                         dump(data), dump(timing), dump(quotes)))

    def update_timing(self, cast_id, timing, quotes):
        self.db.execute("UPDATE charts SET timing=?,quotes=? WHERE id=?",
                        (dump(timing), dump(quotes), cast_id))

    def snapshot(self, data, *, record=None, fingerprint=None):
        record = record or "mr_" + uuid4().hex
        # Store the retry binding only in this snapshot, never in chart data.
        payload = data if fingerprint is None else {**data, "_cast_fingerprint": fingerprint}
        self.db.execute("INSERT INTO snapshots VALUES (?,?)", (record, dump(payload)))
        return record

    def restore(self, record, *, fingerprint=None):
        row = self.db.execute("SELECT payload FROM snapshots WHERE id=?", (record,)).fetchone()
        if not row:
            if fingerprint is not None:
                return None
            raise MeihuaError("未找到此快照，请用原盘编号读盘。", "RECORD_NOT_FOUND")
        data = json.loads(row[0])
        bound = data.pop("_cast_fingerprint", None)
        if fingerprint is not None and bound != fingerprint:
            raise MeihuaError("同一调用编号的参数发生变化", "CALL_CONFLICT", 409)
        return data

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4


class Store:
    def __init__(self, directory):
        self.root = directory
        self.media = directory / "events"
        self.uploads = directory / "uploads"
        for d in (self.media, self.uploads):
            d.mkdir(exist_ok=True, parents=True)
        with self.connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("""CREATE TABLE IF NOT EXISTS events (
              id TEXT PRIMARY KEY, created TEXT, run_id TEXT, source TEXT, title TEXT,
              seconds REAL, item_id INTEGER, kind TEXT, owner INTEGER, alone REAL,
              confidence REAL, review TEXT DEFAULT 'pending', clip TEXT DEFAULT 'encoding',
              telegram TEXT DEFAULT 'off', method TEXT DEFAULT 'YOLO11')""")
            if not any(c[1] == "method" for c in con.execute("PRAGMA table_info(events)")):
                con.execute("ALTER TABLE events ADD COLUMN method TEXT DEFAULT 'YOLO11'")

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.root / "smartvision.sqlite3", timeout=10)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def add(self, run_id, source, title, seconds, item, picture):
        key = uuid4().hex
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        (self.media / f"{key}.jpg").write_bytes(picture)
        with self.connect() as con:
            con.execute(
                """INSERT INTO events
                (id,created,run_id,source,title,seconds,item_id,kind,owner,alone,confidence,method)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    key,
                    now,
                    run_id,
                    source,
                    title,
                    round(seconds, 2),
                    item.uid,
                    item.det.label,
                    item.owner,
                    round(item.elapsed, 2),
                    round(item.det.score, 3) if item.det.method != "Background" else None,
                    item.det.method,
                ),
            )
        return key

    def update(self, key, field, value):
        if field not in {"review", "clip", "telegram"}:
            raise ValueError("Invalid field")
        with self.connect() as con:
            return con.execute(f"UPDATE events SET {field}=? WHERE id=?", (value, key)).rowcount

    def events(self, limit=100, offset=0, review=None, run_id=None):
        where, args = ["1=1"], []
        for field, value in (("run_id", run_id), ("review", review)):
            if value:
                where.append(f"{field}=?")
                args.append(value)
        with self.connect() as con:
            query = "SELECT * FROM events WHERE " + " AND ".join(where)
            rows = con.execute(
                query + " ORDER BY rowid DESC LIMIT ? OFFSET ?", (*args, limit, offset)
            )
            return [dict(row) for row in rows]

    def summary(self):
        with self.connect() as con:
            results = dict(con.execute("SELECT review, COUNT(*) FROM events GROUP BY review"))
        return {key: results.get(key, 0) for key in ("pending", "confirmed", "false")}

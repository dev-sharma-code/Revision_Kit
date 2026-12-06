import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def db():
    path = Path(os.getenv("DB_PATH", "data/revision.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=12)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:
            yield con
    finally:
        con.close()

def init():
    with db() as con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS lectures(
          id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
          chunks TEXT NOT NULL, characters INTEGER NOT NULL, warnings TEXT NOT NULL,
          embedding_model TEXT, vectors BLOB, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS lectures_owner ON lectures(owner);
        CREATE TABLE IF NOT EXISTS kits(
          id TEXT PRIMARY KEY, lecture TEXT NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
          data TEXT NOT NULL, settings TEXT NOT NULL, mode TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS attempts(
          id INTEGER PRIMARY KEY, kit TEXT NOT NULL REFERENCES kits(id) ON DELETE CASCADE,
          result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

def pack(x): return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
def unpack(x): return json.loads(x)

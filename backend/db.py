import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  password TEXT NOT NULL, totp_secret TEXT, totp_step INTEGER NOT NULL DEFAULT -1
);
CREATE TABLE IF NOT EXISTS sessions (
  digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (bucket TEXT PRIMARY KEY, window INTEGER NOT NULL, hits INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS favorites (user_id INTEGER REFERENCES users(id), place_id INTEGER, PRIMARY KEY(user_id, place_id));
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), place_id INTEGER NOT NULL,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), text TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE(user_id, place_id)
);
CREATE TABLE IF NOT EXISTS stamps (
  user_id INTEGER REFERENCES users(id), place_id INTEGER, at TEXT NOT NULL, PRIMARY KEY(user_id, place_id)
);
CREATE TABLE IF NOT EXISTS bookings (
  user_id INTEGER REFERENCES users(id), kind TEXT, target INTEGER, people INTEGER NOT NULL,
  PRIMARY KEY(user_id, kind, target)
);
CREATE TABLE IF NOT EXISTS activations (
  user_id INTEGER REFERENCES users(id), promo_id INTEGER, at TEXT NOT NULL, PRIMARY KEY(user_id, promo_id)
);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, user_id INTEGER REFERENCES users(id),
  payload TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS operation_ids (
  scope TEXT NOT NULL, operation_id TEXT NOT NULL, result TEXT NOT NULL, created INTEGER NOT NULL,
  PRIMARY KEY(scope, operation_id)
);
CREATE TABLE IF NOT EXISTS counters (kind TEXT, target INTEGER, value INTEGER NOT NULL, PRIMARY KEY(kind, target));
"""


def connect():
    path = Path(os.environ.get("MOBILE_DB", Path(__file__).with_name("data") / "mobile.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize():
    with transaction() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)


@contextmanager
def transaction(write=False):
    db = connect()
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()

#the backend's SQLite database: where the file lives, how to connect, the tables, and starting data.
#
#the database is created (and filled with starting data) automatically when the backend starts.
#to wipe it and start fresh:   python -m database.database --reset

import os
import sqlite3
import sys
from datetime import date, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(PROJECT_ROOT, "database", "freeparking.db")


def get_db_path():
    #FREEPARKING_DB can point somewhere else (the tests use a temporary file)
    return os.environ.get("FREEPARKING_DB", DEFAULT_DB_PATH)


def connect():
    db = sqlite3.connect(get_db_path())
    db.row_factory = sqlite3.Row #rows act like dicts: row["name"]
    db.execute("PRAGMA foreign_keys = ON")
    return db


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    points INTEGER NOT NULL DEFAULT 0,
    is_admin INTEGER NOT NULL DEFAULT 0,
    pass_type TEXT,
    pass_expiration TEXT,
    notify_lot_full INTEGER NOT NULL DEFAULT 1,
    notify_events INTEGER NOT NULL DEFAULT 1,
    notify_rewards INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    available INTEGER NOT NULL,
    total INTEGER NOT NULL,
    pass_type TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_lots (
    event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    lot_id INTEGER NOT NULL REFERENCES lots(id) ON DELETE CASCADE,
    PRIMARY KEY (event_id, lot_id)
);

CREATE TABLE IF NOT EXISTS rewards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    points_required INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reward_id INTEGER NOT NULL,
    reward_name TEXT NOT NULL,
    points_spent INTEGER NOT NULL,
    date TEXT NOT NULL
);
"""


def init_db(reset=False):
    #creates the tables if they don't exist, and adds starting data to a brand new database
    path = get_db_path()

    if reset and os.path.exists(path):
        os.remove(path)

    os.makedirs(os.path.dirname(path), exist_ok=True)

    db = connect()

    try:
        db.executescript(SCHEMA)

        if db.execute("SELECT COUNT(*) FROM lots").fetchone()[0] == 0:
            seed(db)

        db.commit()
    finally:
        db.close()


def seed(db):
    #imported here because only a brand new database needs them
    from backend.security import hash_password
    from data.lots import load_lots
    from database.seed_data import USERS, EVENTS, REWARDS

    lots = load_lots(os.path.join(PROJECT_ROOT, "data_files", "lots.txt"))

    for number, lot in enumerate(lots, start=1):
        db.execute(
            "INSERT INTO lots (id, name, available, total, pass_type, x, y, width, height) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (number, lot["name"], lot["available"], lot["total"], lot["pass_type"],
             lot["x"], lot["y"], lot["width"], lot["height"])
        )

    for user in USERS:
        db.execute(
            "INSERT INTO users (username, email, password_hash, points, is_admin, pass_type, "
            "pass_expiration, notify_lot_full, notify_events, notify_rewards) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user["username"], user["email"], hash_password(user["password"]), user["points"],
             int(user["is_admin"]), user["pass_type"], user["pass_expiration"],
             int(user["notify_lot_full"]), int(user["notify_events"]), int(user["notify_rewards"]))
        )

    today = date.today()

    for event in EVENTS:
        event_date = (today + timedelta(days=event["days_from_today"])).isoformat()

        cursor = db.execute(
            "INSERT INTO events (name, date, start_time, end_time) VALUES (?, ?, ?, ?)",
            (event["name"], event_date, event["start_time"], event["end_time"])
        )

        for lot_id in event["lot_ids"]:
            db.execute("INSERT INTO event_lots (event_id, lot_id) VALUES (?, ?)", (cursor.lastrowid, lot_id))

    for reward in REWARDS:
        db.execute(
            "INSERT INTO rewards (name, description, points_required) VALUES (?, ?, ?)",
            (reward["name"], reward["description"], reward["points_required"])
        )


if __name__ == "__main__":
    init_db(reset="--reset" in sys.argv)
    print(f"Database ready at {get_db_path()}")

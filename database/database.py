#the backend's SQLite database (ADR 5.2): where the file lives, how to connect, the tables, and starting data.
#
#the database is created (and filled with starting data) automatically when the backend starts.
#to wipe it and start fresh:   python -m database.database --reset

import os
import sqlite3
import sys
from datetime import date, datetime, timedelta

from data import data_file

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(PROJECT_ROOT, "database", "freeparking.db")

#bump this whenever SCHEMA changes, so an old database file gets a clear message instead of strange errors
SCHEMA_VERSION = 2


def get_db_path():
    #FREEPARKING_DB can point somewhere else (the tests use a temporary file)
    return os.environ.get("FREEPARKING_DB", DEFAULT_DB_PATH)


def connect():
    #check_same_thread=False: FastAPI may finish a request on a different thread than it started on.
    #each request still gets its own connection, so they are never shared
    db = sqlite3.connect(get_db_path(), timeout=10, check_same_thread=False)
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
    notify_rewards INTEGER NOT NULL DEFAULT 1,
    mfa_secret TEXT,                             -- authenticator app key (set up from the Account page)
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    failed_logins INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT
);

-- login tokens. mfa_pending = password was right but the 6-digit code hasn't been entered yet
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    mfa_pending INTEGER NOT NULL DEFAULT 0
);

-- available = the live count (from sensors, or the simulator in demo mode)
CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    available INTEGER NOT NULL,
    total INTEGER NOT NULL,
    pass_type TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    last_updated TEXT
);

-- past counts for every lot: what the prediction model learns from (FR-4).
-- filled by the sensors as they report, and by importing old records (python -m prediction.import_history)
CREATE TABLE IF NOT EXISTS availability_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL REFERENCES lots(id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    available INTEGER NOT NULL,
    total INTEGER NOT NULL,
    source TEXT NOT NULL DEFAULT 'sensor'        -- 'sensor' or 'import'
);
CREATE UNIQUE INDEX IF NOT EXISTS availability_history_lot_time ON availability_history (lot_id, timestamp);

-- campus buildings (used to recommend the lot closest to where you're going)
CREATE TABLE IF NOT EXISTS buildings (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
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

-- reward_name/points_spent are copied so history stays right even if the reward changes later
CREATE TABLE IF NOT EXISTS redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reward_id INTEGER NOT NULL,
    reward_name TEXT NOT NULL,
    points_spent INTEGER NOT NULL,
    date TEXT NOT NULL
);

-- "I parked here". also tells us each user's usual lots (for lot-full alerts)
CREATE TABLE IF NOT EXISTS check_ins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lot_id INTEGER NOT NULL REFERENCES lots(id) ON DELETE CASCADE,
    time TEXT NOT NULL,
    points INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS check_ins_user_time ON check_ins (user_id, time);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type TEXT NOT NULL,                          -- 'lot_full', 'events' or 'rewards'
    message TEXT NOT NULL,
    lot_id INTEGER,
    sent_time TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications (user_id, id);
"""


def init_db(reset=False):
    #creates the tables if they don't exist, and adds starting data to a brand new database
    path = get_db_path()

    if reset and os.path.exists(path):
        os.remove(path)

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    db = connect()

    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        has_tables = db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0] > 0

        if has_tables and version != SCHEMA_VERSION:
            raise RuntimeError(
                f"The database at {path} was made by an older version of FreeParKing. "
                "Back it up if you need it, then run:  python -m database.database --reset"
            )

        db.executescript(SCHEMA)
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

        if db.execute("SELECT COUNT(*) FROM lots").fetchone()[0] == 0:
            seed(db)

        db.commit()
    finally:
        db.close()


def seed(db):
    #imported here because only a brand new database needs them
    from backend.config import DEMO_MODE
    from backend.security import hash_password
    from data.buildings import load_buildings
    from data.lots import load_lots
    from database.seed_data import USERS, EVENTS, REWARDS

    now = datetime.now().isoformat(timespec="seconds")

    #campus layout: always needed
    for number, lot in enumerate(load_lots(data_file("lots.txt")), start=1):
        db.execute(
            "INSERT INTO lots (id, name, available, total, pass_type, x, y, width, height, last_updated) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (number, lot["name"], lot["available"], lot["total"], lot["pass_type"],
             lot["x"], lot["y"], lot["width"], lot["height"], now)
        )

    for number, building in enumerate(load_buildings(data_file("buildings.txt")), start=1):
        db.execute(
            "INSERT INTO buildings (id, name, x, y, width, height) VALUES (?, ?, ?, ?, ?, ?)",
            (number, building["name"], building["x"], building["y"], building["width"], building["height"])
        )

    if not DEMO_MODE:
        return #a real deployment starts with no accounts. make the first admin with: python -m database.create_admin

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
            "INSERT INTO events (name, location, date, start_time, end_time) VALUES (?, ?, ?, ?, ?)",
            (event["name"], event["location"], event_date, event["start_time"], event["end_time"])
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

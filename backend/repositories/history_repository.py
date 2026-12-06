#availability_history: past counts for every lot, which the prediction model learns from


def add(db, lot_id, timestamp, available, total, source="sensor"):
    db.execute(
        "INSERT OR IGNORE INTO availability_history (lot_id, timestamp, available, total, source) VALUES (?, ?, ?, ?, ?)",
        (lot_id, timestamp, available, total, source)
    )


def add_many(db, rows, source="import"):
    #rows: [(lot_id, timestamp, available, total), ...]. a lot can only have one reading per timestamp,
    #so importing the same file twice doesn't add anything twice. returns how many rows were new
    before = db.total_changes
    db.executemany(
        "INSERT OR IGNORE INTO availability_history (lot_id, timestamp, available, total, source) VALUES (?, ?, ?, ?, ?)",
        [(*row, source) for row in rows]
    )
    return db.total_changes - before


def last_timestamp(db, lot_id):
    row = db.execute(
        "SELECT MAX(timestamp) AS last FROM availability_history WHERE lot_id = ?", (lot_id,)
    ).fetchone()
    return row["last"]


def summary(db):
    #how much history there is: {"readings": 1234, "first": "2026-08-24T00:00:00", "last": "..."}
    row = db.execute(
        "SELECT COUNT(*) AS readings, MIN(timestamp) AS first, MAX(timestamp) AS last FROM availability_history"
    ).fetchone()
    return dict(row)

def _with_lot_ids(db, row):
    event = dict(row)
    event["lot_ids"] = [
        lot_row["lot_id"]
        for lot_row in db.execute(
            "SELECT lot_id FROM event_lots WHERE event_id = ? ORDER BY rowid", (event["id"],)
        )
    ]
    return event


def list_upcoming(db, today):
    #today: "YYYY-MM-DD". soonest first
    rows = db.execute(
        "SELECT * FROM events WHERE date >= ? ORDER BY date, start_time", (today,)
    ).fetchall()
    return [_with_lot_ids(db, row) for row in rows]


def find(db, event_id):
    row = db.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    return _with_lot_ids(db, row) if row else None


def create(db, name, event_date, start_time, end_time, lot_ids):
    cursor = db.execute(
        "INSERT INTO events (name, date, start_time, end_time) VALUES (?, ?, ?, ?)",
        (name, event_date, start_time, end_time)
    )

    for lot_id in lot_ids:
        db.execute("INSERT INTO event_lots (event_id, lot_id) VALUES (?, ?)", (cursor.lastrowid, lot_id))

    return cursor.lastrowid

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


def list_all(db):
    #past events too - the prediction model learns how events changed past parking
    rows = db.execute("SELECT * FROM events ORDER BY date, start_time").fetchall()
    return [_with_lot_ids(db, row) for row in rows]


def find(db, event_id):
    row = db.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    return _with_lot_ids(db, row) if row else None


def _set_lots(db, event_id, lot_ids):
    db.execute("DELETE FROM event_lots WHERE event_id = ?", (event_id,))

    for lot_id in lot_ids:
        db.execute("INSERT INTO event_lots (event_id, lot_id) VALUES (?, ?)", (event_id, lot_id))


def create(db, name, location, event_date, start_time, end_time, lot_ids):
    cursor = db.execute(
        "INSERT INTO events (name, location, date, start_time, end_time) VALUES (?, ?, ?, ?, ?)",
        (name, location, event_date, start_time, end_time)
    )
    _set_lots(db, cursor.lastrowid, lot_ids)
    return cursor.lastrowid


def update(db, event_id, name, location, event_date, start_time, end_time, lot_ids):
    db.execute(
        "UPDATE events SET name = ?, location = ?, date = ?, start_time = ?, end_time = ? WHERE id = ?",
        (name, location, event_date, start_time, end_time, event_id)
    )
    _set_lots(db, event_id, lot_ids)


def delete(db, event_id):
    db.execute("DELETE FROM events WHERE id = ?", (event_id,)) #event_lots rows go with it (ON DELETE CASCADE)

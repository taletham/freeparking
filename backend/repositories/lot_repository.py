def list_all(db):
    return [dict(row) for row in db.execute("SELECT * FROM lots ORDER BY id")]


def find(db, lot_id):
    row = db.execute("SELECT * FROM lots WHERE id = ?", (lot_id,)).fetchone()
    return dict(row) if row else None


def set_available(db, lot_id, available, updated_at):
    #updated_at: when this count was measured ("YYYY-MM-DDTHH:MM:SS")
    db.execute("UPDATE lots SET available = ?, last_updated = ? WHERE id = ?", (available, updated_at, lot_id))


def set_total(db, lot_id, total):
    #open spaces can't be more than the lot holds
    db.execute(
        "UPDATE lots SET total = ?, available = MIN(available, ?) WHERE id = ?",
        (total, total, lot_id)
    )


def set_pass_type(db, lot_id, pass_type):
    db.execute("UPDATE lots SET pass_type = ? WHERE id = ?", (pass_type, lot_id))

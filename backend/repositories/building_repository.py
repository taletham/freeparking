def list_all(db):
    return [dict(row) for row in db.execute("SELECT * FROM buildings ORDER BY name")]


def find_by_name(db, name):
    row = db.execute("SELECT * FROM buildings WHERE name = ? COLLATE NOCASE", (name,)).fetchone()
    return dict(row) if row else None

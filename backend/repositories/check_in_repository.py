#"I parked here" records


def add(db, user_id, lot_id, time, points):
    cursor = db.execute(
        "INSERT INTO check_ins (user_id, lot_id, time, points) VALUES (?, ?, ?, ?)",
        (user_id, lot_id, time, points)
    )
    return cursor.lastrowid


def last_for_user(db, user_id):
    row = db.execute(
        "SELECT * FROM check_ins WHERE user_id = ? ORDER BY time DESC, id DESC LIMIT 1", (user_id,)
    ).fetchone()
    return dict(row) if row else None


def regular_user_ids(db, lot_id, since):
    #users who parked at this lot since `since` - it's one of their usual lots
    return [
        row["user_id"]
        for row in db.execute(
            "SELECT DISTINCT user_id FROM check_ins WHERE lot_id = ? AND time >= ?", (lot_id, since)
        )
    ]

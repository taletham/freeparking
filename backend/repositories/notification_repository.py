def add(db, user_id, notification_type, message, sent_time, lot_id=None):
    cursor = db.execute(
        "INSERT INTO notifications (user_id, type, message, lot_id, sent_time) VALUES (?, ?, ?, ?, ?)",
        (user_id, notification_type, message, lot_id, sent_time)
    )
    return cursor.lastrowid


def list_for_user(db, user_id, limit):
    #newest first
    return [
        dict(row)
        for row in db.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
        )
    ]


def unread_count(db, user_id):
    return db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read = 0", (user_id,)
    ).fetchone()[0]


def mark_all_read(db, user_id):
    db.execute("UPDATE notifications SET read = 1 WHERE user_id = ? AND read = 0", (user_id,))


def sent_lot_full_since(db, user_id, lot_id, since):
    #True if this user already got a "lot almost full" alert for this lot since `since`
    return db.execute(
        "SELECT 1 FROM notifications WHERE user_id = ? AND lot_id = ? AND type = 'lot_full' AND sent_time >= ?",
        (user_id, lot_id, since)
    ).fetchone() is not None

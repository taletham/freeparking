def _to_dict(row):
    return dict(row) if row else None


def find_by_id(db, user_id):
    return _to_dict(db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def find_by_username_or_email(db, name):
    #username and email columns are COLLATE NOCASE, so this ignores upper/lower case
    return _to_dict(db.execute(
        "SELECT * FROM users WHERE username = ? OR email = ?", (name, name)
    ).fetchone())


def username_taken(db, username):
    return db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone() is not None


def email_taken(db, email):
    return db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is not None


def create(db, username, email, password_hash):
    cursor = db.execute(
        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
        (username, email, password_hash)
    )
    return cursor.lastrowid


def add_points(db, user_id, points):
    db.execute("UPDATE users SET points = points + ? WHERE id = ?", (points, user_id))


#api preference name -> database column
PREFERENCE_COLUMNS = {
    "lot_full": "notify_lot_full",
    "events": "notify_events",
    "rewards": "notify_rewards",
}


def update_notification_preferences(db, user_id, preferences):
    for name, value in preferences.items():
        column = PREFERENCE_COLUMNS[name] #only known names reach here, so this is safe SQL
        db.execute(f"UPDATE users SET {column} = ? WHERE id = ?", (int(value), user_id))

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


def set_parking_pass(db, user_id, pass_type, expiration):
    db.execute("UPDATE users SET pass_type = ?, pass_expiration = ? WHERE id = ?", (pass_type, expiration, user_id))


#----- login security -----

def set_login_failures(db, user_id, failed_logins, locked_until=None):
    #how many wrong passwords/codes in a row, and (if locked) until when ("YYYY-MM-DDTHH:MM:SS")
    db.execute(
        "UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
        (failed_logins, locked_until, user_id)
    )


def set_mfa(db, user_id, secret, enabled):
    db.execute("UPDATE users SET mfa_secret = ?, mfa_enabled = ? WHERE id = ?", (secret, int(enabled), user_id))


#----- notifications -----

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


def ids_wanting(db, preference, user_ids=None):
    #ids of users who turned on this kind of notification (optionally only among user_ids)
    column = PREFERENCE_COLUMNS[preference]
    ids = [row["id"] for row in db.execute(f"SELECT id FROM users WHERE {column} = 1")]

    if user_ids is not None:
        wanted = set(user_ids)
        ids = [user_id for user_id in ids if user_id in wanted]

    return ids

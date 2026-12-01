#login sessions: which token belongs to which user


def create(db, token, user_id, created_at):
    db.execute(
        "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
        (token, user_id, created_at)
    )


def find_user_id(db, token):
    row = db.execute("SELECT user_id FROM sessions WHERE token = ?", (token,)).fetchone()
    return row["user_id"] if row else None


def delete(db, token):
    db.execute("DELETE FROM sessions WHERE token = ?", (token,))

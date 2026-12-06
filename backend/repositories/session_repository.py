#login sessions: which token belongs to which user


def create(db, token, user_id, created_at, mfa_pending=False):
    db.execute(
        "INSERT INTO sessions (token, user_id, created_at, mfa_pending) VALUES (?, ?, ?, ?)",
        (token, user_id, created_at, int(mfa_pending))
    )


def find(db, token):
    #{"token", "user_id", "created_at", "mfa_pending"} or None
    row = db.execute("SELECT * FROM sessions WHERE token = ?", (token,)).fetchone()
    return dict(row) if row else None


def delete(db, token):
    db.execute("DELETE FROM sessions WHERE token = ?", (token,))


def delete_older_than(db, created_before):
    db.execute("DELETE FROM sessions WHERE created_at < ?", (created_before,))

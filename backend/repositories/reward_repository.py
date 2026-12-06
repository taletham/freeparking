def list_all(db):
    #cheapest first
    return [dict(row) for row in db.execute("SELECT * FROM rewards ORDER BY points_required, id")]


def find(db, reward_id):
    row = db.execute("SELECT * FROM rewards WHERE id = ?", (reward_id,)).fetchone()
    return dict(row) if row else None


def create(db, name, description, points_required):
    cursor = db.execute(
        "INSERT INTO rewards (name, description, points_required) VALUES (?, ?, ?)",
        (name, description, points_required)
    )
    return cursor.lastrowid


def update(db, reward_id, name, description, points_required):
    db.execute(
        "UPDATE rewards SET name = ?, description = ?, points_required = ? WHERE id = ?",
        (name, description, points_required, reward_id)
    )


def delete(db, reward_id):
    #past redemptions keep their own copy of the name and points, so history isn't lost
    db.execute("DELETE FROM rewards WHERE id = ?", (reward_id,))


def add_redemption(db, user_id, reward, redemption_date):
    cursor = db.execute(
        "INSERT INTO redemptions (user_id, reward_id, reward_name, points_spent, date) VALUES (?, ?, ?, ?, ?)",
        (user_id, reward["id"], reward["name"], reward["points_required"], redemption_date)
    )
    return cursor.lastrowid


def find_redemption(db, redemption_id):
    row = db.execute("SELECT * FROM redemptions WHERE id = ?", (redemption_id,)).fetchone()
    return dict(row) if row else None


def list_redemptions(db, user_id):
    #newest first
    return [
        dict(row)
        for row in db.execute("SELECT * FROM redemptions WHERE user_id = ? ORDER BY id DESC", (user_id,))
    ]

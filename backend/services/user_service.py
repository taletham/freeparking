from backend.repositories import user_repository


def to_api_user(user):
    #database row -> the "user" shape the app expects. never includes the password hash
    if user["pass_type"]:
        parking_pass = {"type": user["pass_type"], "expiration_date": user["pass_expiration"]}
    else:
        parking_pass = None

    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "points": user["points"],
        "is_admin": bool(user["is_admin"]),
        "parking_pass": parking_pass,
        "notification_preferences": {
            "lot_full": bool(user["notify_lot_full"]),
            "events": bool(user["notify_events"]),
            "rewards": bool(user["notify_rewards"]),
        },
    }


def get_me(db, user):
    return to_api_user(user_repository.find_by_id(db, user["id"]))


def update_notification_preferences(db, user, preferences):
    #preferences: {"events": False, ...} - anything left out (None) stays the same
    changes = {name: value for name, value in preferences.items() if value is not None}

    user_repository.update_notification_preferences(db, user["id"], changes)
    db.commit()

    return get_me(db, user)

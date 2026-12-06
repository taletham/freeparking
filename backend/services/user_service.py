from datetime import date, datetime

from backend.errors import ServiceError
from backend.repositories import user_repository
from data.constants import PASS_TYPES


def to_api_user(user):
    #database row -> the "user" shape the app expects. never includes the password hash or MFA key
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
        "mfa_enabled": bool(user["mfa_enabled"]),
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


def set_parking_pass(db, user, pass_type, expiration_date):
    #pass_type None/"" removes the pass
    if not pass_type:
        user_repository.set_parking_pass(db, user["id"], None, None)
        db.commit()
        return get_me(db, user)

    if pass_type not in PASS_TYPES:
        raise ServiceError(f"Pass type must be one of: {', '.join(PASS_TYPES)}.")

    try:
        expiration = datetime.strptime((expiration_date or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ServiceError("Expiration date must look like 2027-05-31.") from None

    if expiration < date.today():
        raise ServiceError("That parking pass has already expired.")

    user_repository.set_parking_pass(db, user["id"], pass_type, expiration.isoformat())
    db.commit()
    return get_me(db, user)


def valid_pass_type(user):
    #the user's pass type if they have one that hasn't expired, otherwise None
    if user and user["pass_type"] and (user["pass_expiration"] or "") >= date.today().isoformat():
        return user["pass_type"]

    return None

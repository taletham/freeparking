#administrator tools (FR-5: administrators maintain parking information). routes make sure only admins reach these

from datetime import date, datetime

from backend.errors import NotFoundError, ServiceError
from backend.repositories import event_repository, lot_repository, reward_repository
from backend.services import notification_service
from backend.services.lot_service import find_lot, to_api_lot
from data.constants import PASS_TYPES

MAX_NAME_LENGTH = 100


#----- lots -----

def update_lot(db, lot_id, total=None, pass_type=None):
    #changes how many spaces a lot has and/or which pass it requires.
    #open spaces aren't set by admins - they come from the lot's sensors
    find_lot(db, lot_id)

    if total is not None and not 1 <= total <= 100_000:
        raise ServiceError("A lot needs between 1 and 100,000 spaces.")

    if pass_type is not None and pass_type not in PASS_TYPES:
        raise ServiceError(f"Pass type must be one of: {', '.join(PASS_TYPES)}.")

    if total is not None:
        lot_repository.set_total(db, lot_id, total)

    if pass_type is not None:
        lot_repository.set_pass_type(db, lot_id, pass_type)

    db.commit()
    return to_api_lot(find_lot(db, lot_id))


#----- events -----

def _clean_event(db, name, location, event_date, start_time, end_time, lot_ids):
    #checks an event and returns it tidied up: (name, location, date, start, end, lot_ids)
    name = (name or "").strip()
    location = (location or "").strip()

    if not name:
        raise ServiceError("Please enter an event name.")

    if len(name) > MAX_NAME_LENGTH or len(location) > MAX_NAME_LENGTH:
        raise ServiceError(f"Names and locations can be at most {MAX_NAME_LENGTH} characters.")

    try:
        day = datetime.strptime((event_date or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ServiceError("Date must look like 2026-12-05.") from None

    try:
        start = datetime.strptime((start_time or "").strip(), "%H:%M")
        end = datetime.strptime((end_time or "").strip(), "%H:%M")
    except ValueError:
        raise ServiceError("Times must look like 18:00 (24-hour).") from None

    if end <= start:
        raise ServiceError("The event has to end after it starts.")

    if not lot_ids:
        raise ServiceError("Please pick at least one affected lot.")

    for lot_id in lot_ids:
        find_lot(db, lot_id)

    #past events are allowed: recording them helps the prediction model learn how events affect parking
    return name, location, day.isoformat(), start.strftime("%H:%M"), end.strftime("%H:%M"), list(dict.fromkeys(lot_ids))


def _find_event(db, event_id):
    event = event_repository.find(db, event_id)

    if event is None:
        raise NotFoundError("That event doesn't exist.")

    return event


def add_event(db, name, location, event_date, start_time, end_time, lot_ids):
    cleaned = _clean_event(db, name, location, event_date, start_time, end_time, lot_ids)
    event_id = event_repository.create(db, *cleaned)
    event = event_repository.find(db, event_id)

    if event["date"] >= date.today().isoformat():
        lot_names = ", ".join(find_lot(db, lot_id)["name"] for lot_id in event["lot_ids"])
        where = f" at {event['location']}" if event["location"] else ""
        day = datetime.strptime(event["date"], "%Y-%m-%d")

        notification_service.notify_everyone(
            db, "events",
            f"{event['name']}{where} on {day:%b} {day.day}, "
            f"{_friendly_time(event['start_time'])} - {_friendly_time(event['end_time'])}. "
            f"Expect busier parking at {lot_names}."
        )

    db.commit()
    return event


def _friendly_time(time_text):
    #"18:00" -> "6:00 PM"
    moment = datetime.strptime(time_text, "%H:%M")
    return f"{moment.hour % 12 or 12}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def update_event(db, event_id, name, location, event_date, start_time, end_time, lot_ids):
    _find_event(db, event_id)
    cleaned = _clean_event(db, name, location, event_date, start_time, end_time, lot_ids)

    event_repository.update(db, event_id, *cleaned)
    db.commit()
    return event_repository.find(db, event_id)


def delete_event(db, event_id):
    _find_event(db, event_id)
    event_repository.delete(db, event_id)
    db.commit()
    return {"ok": True}


#----- rewards -----

def _clean_reward(name, description, points_required):
    name = (name or "").strip()
    description = (description or "").strip()

    if not name:
        raise ServiceError("Please enter a reward name.")

    if len(name) > MAX_NAME_LENGTH or len(description) > 300:
        raise ServiceError("That name or description is too long.")

    if not 0 < points_required <= 1_000_000:
        raise ServiceError("Points must be more than 0.")

    return name, description, points_required


def _find_reward(db, reward_id):
    reward = reward_repository.find(db, reward_id)

    if reward is None:
        raise NotFoundError("That reward doesn't exist.")

    return reward


def add_reward(db, name, description, points_required):
    reward_id = reward_repository.create(db, *_clean_reward(name, description, points_required))
    reward = reward_repository.find(db, reward_id)

    notification_service.notify_everyone(
        db, "rewards", f"New reward: {reward['name']} for {reward['points_required']} points."
    )

    db.commit()
    return reward


def update_reward(db, reward_id, name, description, points_required):
    _find_reward(db, reward_id)
    reward_repository.update(db, reward_id, *_clean_reward(name, description, points_required))
    db.commit()
    return reward_repository.find(db, reward_id)


def delete_reward(db, reward_id):
    _find_reward(db, reward_id)
    reward_repository.delete(db, reward_id)
    db.commit()
    return {"ok": True}

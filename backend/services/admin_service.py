#administrator tools (FR-5). routes make sure only admins reach these

from datetime import datetime

from backend.errors import ServiceError
from backend.repositories import event_repository, lot_repository, reward_repository
from backend.services.lot_service import find_lot, to_api_lot
from data.constants import PASS_TYPES


def update_lot(db, lot_id, total=None, pass_type=None):
    #changes how many spaces a lot has and/or which pass it requires.
    #open spaces aren't set by admins - they come from live parking data
    find_lot(db, lot_id)

    if total is not None and total < 1:
        raise ServiceError("A lot needs at least 1 space.")

    if pass_type is not None and pass_type not in PASS_TYPES:
        raise ServiceError(f"Pass type must be one of: {', '.join(PASS_TYPES)}.")

    if total is not None:
        lot_repository.set_total(db, lot_id, total)

    if pass_type is not None:
        lot_repository.set_pass_type(db, lot_id, pass_type)

    db.commit()
    return to_api_lot(find_lot(db, lot_id))


def add_event(db, name, event_date, start_time, end_time, lot_ids):
    name = name.strip()

    if not name:
        raise ServiceError("Please enter an event name.")

    try:
        datetime.strptime(event_date.strip(), "%Y-%m-%d")
    except ValueError:
        raise ServiceError("Date must look like 2026-12-05.") from None

    try:
        start = datetime.strptime(start_time.strip(), "%H:%M")
        end = datetime.strptime(end_time.strip(), "%H:%M")
    except ValueError:
        raise ServiceError("Times must look like 18:00 (24-hour).") from None

    if end <= start:
        raise ServiceError("The event has to end after it starts.")

    if not lot_ids:
        raise ServiceError("Please list at least one affected lot.")

    for lot_id in lot_ids:
        find_lot(db, lot_id)

    event_id = event_repository.create(
        db, name, event_date.strip(), start.strftime("%H:%M"), end.strftime("%H:%M"), list(dict.fromkeys(lot_ids))
    )
    db.commit()

    return event_repository.find(db, event_id)


def add_reward(db, name, description, points_required):
    name = name.strip()

    if not name:
        raise ServiceError("Please enter a reward name.")

    if points_required <= 0:
        raise ServiceError("Points must be more than 0.")

    reward_id = reward_repository.create(db, name, description.strip(), points_required)
    db.commit()

    return reward_repository.find(db, reward_id)

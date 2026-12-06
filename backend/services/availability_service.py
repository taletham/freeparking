#live parking data (FR-2): the ONE place a lot's open-space count changes.
#
#counts arrive from the lots' sensors / gate counters through POST /sensors/readings
#(or, in demo mode only, from traffic_simulator.py). every count:
#  1. updates the lot's live count and "last updated" time (what the map shows)
#  2. is saved to availability_history every few minutes (what the prediction model learns from)
#  3. alerts regular parkers if the lot just became almost full
#
#two kinds of sensor are supported, per lot:
#  - occupancy sensors / cameras that report how many spaces are open:   {"lot_id": 1, "available": 512}
#  - gate counters that report cars in and out since their last report: {"lot_id": 1, "entered": 4, "exited": 1}

import hmac
from datetime import datetime, timedelta

from backend import config
from backend.errors import NotLoggedInError, ServiceError, ServiceUnavailableError
from backend.repositories import history_repository, lot_repository
from backend.services import notification_service
from backend.services.lot_service import find_lot, to_api_lot

MAX_READINGS_PER_REQUEST = 500
MAX_CLOCK_SKEW_MINUTES = 5 #a reading can't be from the future (beyond small clock differences)


def check_sensor_key(key):
    if not config.SENSOR_KEY:
        raise ServiceUnavailableError("Sensor input isn't set up on this server (FREEPARKING_SENSOR_KEY).")

    if not key or not hmac.compare_digest(key, config.SENSOR_KEY):
        raise NotLoggedInError("Wrong or missing sensor key.")


def set_lot_count(db, lot, available, measured_at, record_history=True):
    #sets one lot's open spaces (doesn't commit - the caller does). lot: the lot's database row
    available = max(0, min(lot["total"], int(available)))
    measured_text = measured_at.isoformat(timespec="seconds")

    lot_repository.set_available(db, lot["id"], available, measured_text)

    if record_history:
        last = history_repository.last_timestamp(db, lot["id"])
        interval = timedelta(minutes=config.HISTORY_INTERVAL_MINUTES)

        if last is None or measured_at - datetime.fromisoformat(last) >= interval:
            history_repository.add(db, lot["id"], measured_text, available, lot["total"], "sensor")

    notification_service.lot_count_changed(db, lot, lot["available"], available)
    return available


def record_sensor_readings(db, readings):
    #readings: list of dicts like the examples at the top. returns the updated lots
    if not readings:
        raise ServiceError("Send at least one reading.")

    if len(readings) > MAX_READINGS_PER_REQUEST:
        raise ServiceError(f"Send at most {MAX_READINGS_PER_REQUEST} readings at a time.")

    now = datetime.now()
    updated = {}

    #check everything first, so a bad reading doesn't leave the others half-saved
    checked = []

    for reading in readings:
        lot = find_lot(db, reading.lot_id)
        measured_at = _reading_time(reading.time, now)

        if reading.available is not None:
            if reading.entered is not None or reading.exited is not None:
                raise ServiceError(f"Lot {lot['id']}: send either 'available' or 'entered'/'exited', not both.")

            if reading.available < 0:
                raise ServiceError(f"Lot {lot['id']}: 'available' can't be negative.")
        elif reading.entered is None and reading.exited is None:
            raise ServiceError(f"Lot {lot['id']}: send 'available', or 'entered'/'exited'.")
        elif (reading.entered or 0) < 0 or (reading.exited or 0) < 0:
            raise ServiceError(f"Lot {lot['id']}: 'entered' and 'exited' can't be negative.")

        checked.append((reading, measured_at))

    for reading, measured_at in sorted(checked, key=lambda item: item[1]):
        lot = find_lot(db, reading.lot_id) #fresh, in case an earlier reading changed it

        last_updated = datetime.fromisoformat(lot["last_updated"]) if lot["last_updated"] else None

        if reading.available is not None:
            if last_updated and measured_at < last_updated:
                continue #older than the count we already show (e.g. a sensor catching up after being offline)

            available = reading.available
        else:
            #cars in/out always count, even if they arrive late. the time shown stays the newest one
            available = lot["available"] - (reading.entered or 0) + (reading.exited or 0)
            measured_at = max(measured_at, last_updated or measured_at)

        set_lot_count(db, lot, available, measured_at)
        updated[lot["id"]] = True

    db.commit()
    return [to_api_lot(find_lot(db, lot_id)) for lot_id in updated]


def _reading_time(text, now):
    if not text:
        return now

    try:
        measured_at = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ServiceError("Reading times must look like 2026-12-05T14:30:00.") from None

    if measured_at.tzinfo is not None: #convert to the server's local time, which everything else uses
        measured_at = measured_at.astimezone().replace(tzinfo=None)

    if measured_at > now + timedelta(minutes=MAX_CLOCK_SKEW_MINUTES):
        raise ServiceError("A reading's time is in the future. Check the sensor's clock.")

    return measured_at

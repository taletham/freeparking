#parking lots: live availability (FR-2), recommendations, predictions (FR-4), and check-ins (rewards)

import math
from datetime import date, datetime, timedelta

from backend import config
from backend.errors import NotFoundError, ServiceError, ServiceUnavailableError
from backend.repositories import (
    building_repository, check_in_repository, event_repository, lot_repository, user_repository
)
from backend.services import traffic_simulator
from backend.services.user_service import to_api_user, valid_pass_type

MAX_PREDICTION_HOURS = 3 #the model is trained to predict 1-3 hours ahead
CHECK_IN_COOLDOWN_HOURS = 2 #one check-in every 2 hours, so points can't be farmed

#recommendations (Meeting 4: score lots by open space and by where the user is going)
OPEN_SPACE_WEIGHT = 0.5 #with a destination, half the score is open space and half is closeness
MAX_WALK_MINUTES = 15 #lots this far away (or more) get no points for closeness
METERS_PER_MAP_PIXEL = 0.5 #the campus map is about 2 km wide and 4025 map pixels wide
WALKING_METERS_PER_MINUTE = 80


def reward_points(lot):
    #emptier lots give points, to move traffic away from busy lots (incentives goal)
    percent_open = lot["available"] / lot["total"] if lot["total"] else 0

    if percent_open >= 0.5:
        return 20

    if percent_open >= 0.4:
        return 10

    return 0


def is_stale(lot):
    #True if the lot's sensor hasn't reported for a while (the app warns the count may be out of date)
    if not lot["last_updated"]:
        return True

    age = datetime.now() - datetime.fromisoformat(lot["last_updated"])
    return age > timedelta(minutes=config.SENSOR_STALE_MINUTES)


def to_api_lot(lot):
    result = dict(lot)
    result["reward_points"] = reward_points(lot)
    result["data_stale"] = is_stale(lot)
    return result


def find_lot(db, lot_id):
    lot = lot_repository.find(db, lot_id)

    if lot is None:
        raise NotFoundError("That lot doesn't exist.")

    return lot


def get_lots(db):
    traffic_simulator.simulate(db)
    return [to_api_lot(lot) for lot in lot_repository.list_all(db)]


def get_buildings(db):
    #campus buildings, for picking where you're going
    return [
        {"id": building["id"], "name": building["name"]}
        for building in building_repository.list_all(db)
    ]


#----- recommendations -----

def walk_minutes(lot, building):
    lot_x, lot_y = lot["x"] + lot["width"] / 2, lot["y"] + lot["height"] / 2
    building_x, building_y = building["x"] + building["width"] / 2, building["y"] + building["height"] / 2

    meters = math.hypot(lot_x - building_x, lot_y - building_y) * METERS_PER_MAP_PIXEL
    return max(1, round(meters / WALKING_METERS_PER_MINUTE))


def get_recommended_lots(db, limit, destination=None, user=None):
    #the best lots to park in right now, best first.
    #  - lots with no open spaces are never recommended
    #  - if the user has a parking pass, lots for that pass come first
    #  - score = how empty the lot is, plus (if a destination is given) how close it is
    traffic_simulator.simulate(db)

    building = None

    if destination:
        building = building_repository.find_by_name(db, destination.strip())

        if building is None:
            raise NotFoundError("That building isn't on the campus map.")

    pass_type = valid_pass_type(user)
    ranked = []

    for lot in lot_repository.list_all(db):
        if lot["available"] <= 0 or not lot["total"]:
            continue

        percent_open = lot["available"] / lot["total"]
        result = to_api_lot(lot)

        if building:
            result["walk_minutes"] = walk_minutes(lot, building)
            closeness = max(0.0, 1 - result["walk_minutes"] / MAX_WALK_MINUTES)
            score = OPEN_SPACE_WEIGHT * percent_open + (1 - OPEN_SPACE_WEIGHT) * closeness
        else:
            score = percent_open

        result["matches_pass"] = pass_type is None or lot["pass_type"] == pass_type
        result["score"] = round(score, 3)
        ranked.append(result)

    ranked.sort(key=lambda lot: (lot["matches_pass"], lot["score"]), reverse=True)
    return ranked[:max(1, min(limit, 10))]


#----- predictions -----

def get_predictions(db, lot_id, hours):
    if not 1 <= hours <= MAX_PREDICTION_HOURS:
        raise ServiceError(f"Predictions can be 1 to {MAX_PREDICTION_HOURS} hours ahead.")

    traffic_simulator.simulate(db)
    lot = find_lot(db, lot_id)
    events = event_repository.list_upcoming(db, date.today().isoformat())

    try:
        from prediction.model import predict_availability #random forest model (FR-4)
        return predict_availability(lot, datetime.now(), hours, events)
    except (ImportError, FileNotFoundError):
        raise ServiceUnavailableError("Predictions aren't available right now.") from None


#----- check-ins -----

def check_in(db, user, lot_id):
    #"I parked here": gives the lot's reward points (the incentives that move traffic to emptier lots)
    traffic_simulator.simulate(db)
    lot = find_lot(db, lot_id)

    if lot["available"] <= 0:
        raise ServiceError("Sorry, this lot is full.")

    now = datetime.now()
    last = check_in_repository.last_for_user(db, user["id"])

    if last:
        wait = datetime.fromisoformat(last["time"]) + timedelta(hours=CHECK_IN_COOLDOWN_HOURS) - now

        if wait > timedelta(0):
            minutes = max(1, math.ceil(wait.total_seconds() / 60))
            raise ServiceError(f"You already checked in recently. You can check in again in {minutes} minutes.")

    points = reward_points(lot)

    check_in_repository.add(db, user["id"], lot_id, now.isoformat(timespec="seconds"), points)
    user_repository.add_points(db, user["id"], points)

    if config.DEMO_MODE:
        #in the real system the lot's sensors count the car. the simulated lots need a hand
        lot_repository.set_available(db, lot_id, lot["available"] - 1, now.isoformat(timespec="seconds"))

    db.commit()

    return {"points_earned": points, "user": to_api_user(user_repository.find_by_id(db, user["id"]))}

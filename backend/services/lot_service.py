from datetime import date, datetime

from backend.errors import NotFoundError, ServiceError, ServiceUnavailableError
from backend.repositories import event_repository, lot_repository, user_repository
from backend.services import traffic_simulator
from backend.services.user_service import to_api_user

MAX_PREDICTION_HOURS = 12


def reward_points(lot):
    #emptier lots give points, to move traffic away from busy lots (incentives goal)
    percent_open = lot["available"] / lot["total"] if lot["total"] else 0

    if percent_open >= 0.5:
        return 20

    if percent_open >= 0.4:
        return 10

    return 0


def to_api_lot(lot):
    result = dict(lot)
    result["reward_points"] = reward_points(lot)
    return result


def find_lot(db, lot_id):
    lot = lot_repository.find(db, lot_id)

    if lot is None:
        raise NotFoundError("That lot doesn't exist.")

    return lot


def get_lots(db):
    traffic_simulator.simulate(db)
    return [to_api_lot(lot) for lot in lot_repository.list_all(db)]


def get_recommended_lots(db, limit):
    #best lot = the most open (by percent). the scoring can get smarter later
    traffic_simulator.simulate(db)

    open_lots = [lot for lot in lot_repository.list_all(db) if lot["available"] > 0]
    open_lots.sort(key=lambda lot: lot["available"] / lot["total"], reverse=True)

    return [to_api_lot(lot) for lot in open_lots[:max(1, limit)]]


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


def check_in(db, user, lot_id):
    #"I parked here": takes a space and gives the lot's reward points
    traffic_simulator.simulate(db)
    lot = find_lot(db, lot_id)

    if lot["available"] <= 0:
        raise ServiceError("Sorry, this lot is full.")

    points = reward_points(lot)

    lot_repository.set_available(db, lot_id, lot["available"] - 1)
    user_repository.add_points(db, user["id"], points)
    db.commit()

    return {"points_earned": points, "user": to_api_user(user_repository.find_by_id(db, user["id"]))}

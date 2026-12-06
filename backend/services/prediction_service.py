#keeping the prediction model up to date ("the prediction model should update quickly to new information").
#administrators can see how accurate the model is and retrain it from the Admin page; the scheduler
#also retrains it automatically once there is real history. training runs on a background thread
#because it takes a little while, and the app keeps using the old model until the new one is ready

import threading
from datetime import datetime

from backend.errors import ServiceError
from backend.repositories import history_repository

_state = {"training": False, "last_error": None}
_lock = threading.Lock()


def get_status(db):
    try:
        from prediction.model import get_metrics
        metrics = get_metrics()
    except ImportError:
        metrics = None

    return {
        "training": _state["training"],
        "last_error": _state["last_error"],
        "history": history_repository.summary(db), #real readings stored so far (sensors + imports)
        "metrics": metrics, #results of the last training run (accuracy, data source, when...)
    }


def start_retraining():
    #returns False if a training run is already going
    with _lock:
        if _state["training"]:
            return False

        _state["training"] = True
        _state["last_error"] = None

    threading.Thread(target=_train, daemon=True).start()
    return True


def retrain(db):
    #POST /admin/model/retrain
    if not start_retraining():
        raise ServiceError("The model is already being retrained.")

    return get_status(db)


def _train():
    try:
        from prediction.model import train
        metrics = train(quiet=True)
        print(f"[prediction] retrained on {metrics['data_source']} history: "
              f"{metrics['accuracy_within_10_percent']:.1%} accurate")
    except Exception as error: #report it on the Admin page instead of crashing the thread
        _state["last_error"] = f"{datetime.now():%b %d %H:%M}: {error}"
        print(f"[prediction] retraining failed: {error}")
    finally:
        _state["training"] = False

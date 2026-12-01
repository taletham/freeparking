#DEMO ONLY: moves simulated cars in and out of the lots so the app can show real-time updates.
#in the real system, lot counts would come from sensors/gate counters at each lot instead.
#it runs whenever lot data is read (no background thread needed): it catches up on every
#SIMULATION_STEP_SECONDS that passed since the last time.

import random
import threading
import time

from backend.repositories import lot_repository

SIMULATION_STEP_SECONDS = 2
TRAFFIC_MODES = ["normal", "rush hour", "leaving"]
TRAFFIC_TREND = {"normal": 0, "rush hour": -1, "leaving": 1} #which way open spaces drift
RANDOM_SWING = 0.01 #each step, each lot randomly changes by up to 1% of its spaces
TREND_SPEED = 0.03 #rush hour / leaving: an extra 3% of spaces per step

_state = {"mode": "normal", "last_step": time.monotonic()}
_lock = threading.Lock() #requests can arrive at the same time


def current_mode():
    return _state["mode"]


def simulate(db):
    with _lock:
        now = time.monotonic()
        steps = int((now - _state["last_step"]) / SIMULATION_STEP_SECONDS)

        if steps <= 0:
            return

        _state["last_step"] += steps * SIMULATION_STEP_SECONDS
        trend = TRAFFIC_TREND[_state["mode"]]

        lots = lot_repository.list_all(db)

        for _ in range(min(steps, 30)): #cap it so a long pause doesn't empty every lot
            for lot in lots:
                swing = max(1, round(lot["total"] * RANDOM_SWING))
                change = random.randint(-swing, swing)
                change += trend * max(1, round(lot["total"] * TREND_SPEED))

                lot["available"] = max(0, min(lot["total"], lot["available"] + change))

        for lot in lots:
            lot_repository.set_available(db, lot["id"], lot["available"])

        db.commit()


def next_mode(db):
    #normal -> rush hour -> leaving -> normal
    simulate(db) #finish the old mode up to now first

    index = TRAFFIC_MODES.index(_state["mode"])
    _state["mode"] = TRAFFIC_MODES[(index + 1) % len(TRAFFIC_MODES)]

    return _state["mode"]

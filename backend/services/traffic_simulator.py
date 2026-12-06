#DEMO MODE ONLY (FREEPARKING_DEMO=1): moves simulated cars in and out of the lots, standing in for the
#lots' sensors so the app can show real-time updates without real hardware.
#with FREEPARKING_DEMO=0 this does nothing, and counts only come from POST /sensors/readings.
#
#it runs whenever lot data is read (no background thread needed): it catches up on every
#SIMULATION_STEP_SECONDS that passed since the last time. simulated counts go through the same
#availability_service.set_lot_count as real sensor counts (so lot-full alerts work in the demo),
#but they are NOT saved to the history the prediction model learns from

import random
import threading
import time
from datetime import datetime

from backend import config
from backend.repositories import lot_repository

SIMULATION_STEP_SECONDS = 2
TRAFFIC_MODES = ["normal", "rush hour", "leaving"]
TRAFFIC_TREND = {"normal": 0, "rush hour": -1, "leaving": 1} #which way open spaces drift
RANDOM_SWING = 0.01 #each step, each lot randomly changes by up to 1% of its spaces
TREND_SPEED = 0.03 #rush hour / leaving: an extra 3% of spaces per step

_state = {"mode": "normal", "last_step": time.monotonic()}
_lock = threading.Lock() #requests can arrive at the same time


def is_running():
    return config.DEMO_MODE


def current_mode():
    return _state["mode"] if is_running() else "off"


def simulate(db):
    if not is_running():
        return

    from backend.services.availability_service import set_lot_count #imported here to avoid an import loop

    with _lock:
        now = time.monotonic()
        steps = int((now - _state["last_step"]) / SIMULATION_STEP_SECONDS)

        if steps <= 0:
            return

        _state["last_step"] += steps * SIMULATION_STEP_SECONDS
        trend = TRAFFIC_TREND[_state["mode"]]
        measured_at = datetime.now()

        for lot in lot_repository.list_all(db):
            available = lot["available"]

            for _ in range(min(steps, 30)): #cap it so a long pause doesn't empty every lot
                swing = max(1, round(lot["total"] * RANDOM_SWING))
                change = random.randint(-swing, swing)
                change += trend * max(1, round(lot["total"] * TREND_SPEED))

                available = max(0, min(lot["total"], available + change))

            set_lot_count(db, lot, available, measured_at, record_history=False)

        db.commit()


def next_mode(db):
    #normal -> rush hour -> leaving -> normal
    simulate(db) #finish the old mode up to now first

    index = TRAFFIC_MODES.index(_state["mode"])
    _state["mode"] = TRAFFIC_MODES[(index + 1) % len(TRAFFIC_MODES)]

    return _state["mode"]

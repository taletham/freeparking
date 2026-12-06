#jobs the backend runs by itself on a timer, on one background thread:
#  - back up the database every FREEPARKING_BACKUP_INTERVAL_HOURS (NFR-3.1.4: backed up hourly)
#  - retrain the prediction model every FREEPARKING_RETRAIN_INTERVAL_HOURS, once there is enough real history
#  - delete expired login sessions

import threading
import time

from backend import config

CHECK_EVERY_SECONDS = 60

_stop = threading.Event()
_thread = None


def start():
    global _thread

    if _thread is not None and _thread.is_alive():
        return

    _stop.clear()
    _thread = threading.Thread(target=_run, name="freeparking-scheduler", daemon=True)
    _thread.start()


def stop():
    _stop.set()


def _run():
    started = time.monotonic()
    last_run = {"backup": started, "retrain": started, "sessions": 0.0}

    while not _stop.wait(CHECK_EVERY_SECONDS):
        now = time.monotonic()

        if _due(last_run["backup"], config.BACKUP_INTERVAL_HOURS, now):
            last_run["backup"] = now
            _safely("backup", _backup)

        if _due(last_run["retrain"], config.RETRAIN_INTERVAL_HOURS, now):
            last_run["retrain"] = now
            _safely("retrain", _retrain_if_real_history)

        if _due(last_run["sessions"], 1, now):
            last_run["sessions"] = now
            _safely("sessions", _remove_expired_sessions)


def _due(last, interval_hours, now):
    return interval_hours > 0 and now - last >= interval_hours * 3600


def _safely(name, job):
    try:
        job()
    except Exception as error: #one failed job must not stop the others
        print(f"[scheduler] {name} failed: {error}")


def _backup():
    from database.backup import make_backup
    print(f"[scheduler] database backed up to {make_backup()}")


def _retrain_if_real_history():
    #the simulated history never changes, so there's nothing new to learn until real records exist
    from prediction.data_processing import MIN_REAL_HISTORY_DAYS, history_days, load_database_history
    from backend.services import prediction_service

    if history_days(load_database_history()) >= MIN_REAL_HISTORY_DAYS:
        prediction_service.start_retraining()


def _remove_expired_sessions():
    from backend.services import auth_service
    from database.database import connect

    db = connect()

    try:
        auth_service.remove_expired_sessions(db)
    finally:
        db.close()

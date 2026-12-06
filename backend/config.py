#every backend setting in one place. all of them come from environment variables so the same code
#runs as a demo on a laptop or as the real system on a server (see the README's Configuration section)

import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _flag(name, default):
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


def _number(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


#DEMO MODE (default on). turns on:
#  - simulated cars moving in and out of the lots (in place of real sensors)
#  - the /demo routes (Ctrl+R in the app)
#  - demo accounts, events and rewards in a brand new database
#set FREEPARKING_DEMO=0 for a real deployment: lot counts then only come from /sensors/readings
DEMO_MODE = _flag("FREEPARKING_DEMO", "1")

#shared secret that parking sensors / gate counters send in the X-Sensor-Key header.
#if it's not set, the sensor endpoint is turned off
SENSOR_KEY = os.environ.get("FREEPARKING_SENSOR_KEY", "").strip()

#a lot whose sensor hasn't reported for this long is shown as "data may be out of date"
SENSOR_STALE_MINUTES = _number("FREEPARKING_SENSOR_STALE_MINUTES", "15")

#how often a lot's count is saved to the availability history the prediction model learns from
HISTORY_INTERVAL_MINUTES = _number("FREEPARKING_HISTORY_INTERVAL_MINUTES", "5")

#hourly backups of the database (NFR-3.1.4)
BACKUP_DIR = os.environ.get("FREEPARKING_BACKUP_DIR", os.path.join(PROJECT_ROOT, "database", "backups"))
BACKUP_INTERVAL_HOURS = _number("FREEPARKING_BACKUP_INTERVAL_HOURS", "1") #0 = no automatic backups
BACKUP_KEEP = int(_number("FREEPARKING_BACKUP_KEEP", "48")) #how many backups to keep

#retrain the prediction model on the newest history (only once there is real history to learn from)
RETRAIN_INTERVAL_HOURS = _number("FREEPARKING_RETRAIN_INTERVAL_HOURS", "24") #0 = only retrain by hand

#optional third-party push notification service (ADR 5.4). every in-app notification is also
#POSTed as JSON to this URL, e.g. a Firebase Cloud Messaging relay or an ntfy.sh topic
PUSH_WEBHOOK_URL = os.environ.get("FREEPARKING_PUSH_WEBHOOK", "").strip()

#login sessions
SESSION_DAYS = _number("FREEPARKING_SESSION_DAYS", "7")
ADMIN_SESSION_HOURS = _number("FREEPARKING_ADMIN_SESSION_HOURS", "12") #stricter for admin tools

#too many wrong passwords in a row locks the account for a while
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15

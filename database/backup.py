#database backups (NFR-3.1.4: user information backed up hourly).
#the backend makes one automatically every FREEPARKING_BACKUP_INTERVAL_HOURS (default 1) and keeps
#the newest FREEPARKING_BACKUP_KEEP (default 48).
#
#make one by hand:       python -m database.backup
#restore one:            stop the backend, then copy the backup file over database/freeparking.db

import os
import sqlite3
from datetime import datetime

from backend import config
from database.database import connect, get_db_path

BACKUP_PREFIX = "freeparking-"


def make_backup(backup_dir=None, keep=None):
    #copies the live database safely (even while it's being used) and deletes the oldest extra backups.
    #returns the new backup's path
    backup_dir = backup_dir or config.BACKUP_DIR
    keep = config.BACKUP_KEEP if keep is None else keep

    os.makedirs(backup_dir, exist_ok=True)
    path = os.path.join(backup_dir, f"{BACKUP_PREFIX}{datetime.now():%Y%m%d-%H%M%S-%f}.db")

    source = connect()
    target = sqlite3.connect(path)

    try:
        source.backup(target) #sqlite's online backup: a consistent copy without stopping the server
    finally:
        target.close()
        source.close()

    backups = sorted(name for name in os.listdir(backup_dir) if name.startswith(BACKUP_PREFIX))

    for old in backups[:-keep] if keep > 0 else []:
        os.remove(os.path.join(backup_dir, old))

    return path


if __name__ == "__main__":
    print(f"Backed up {get_db_path()} to {make_backup()}")

#imports past parking records into the database, so the prediction model can learn from real data.
#
#   python -m prediction.import_history records.csv
#   python -m prediction.model                          <- then retrain
#
#the CSV needs a header row with these columns (any others are ignored):
#   timestamp            when the count was taken, e.g. 2026-09-14 08:00 or 2026-09-14T08:00:00
#   lot_id or lot_name   which lot (ids/names as shown on the admin page, from data_files/lots.txt)
#   available or occupied   open spaces, or spaces in use
#   total (optional)     the lot's size at that time (default: its size now)
#
#readings can be any interval (every 5 minutes, hourly...) - the model averages them per hour.
#importing the same file twice is safe: a lot only keeps one reading per timestamp.
#prediction/data/parking_history.csv (the simulated semester) is in this format, if you want an example

import sys

import pandas as pd

from backend.repositories import history_repository
from database.database import connect, init_db


def import_history(path):
    #returns (rows read, rows added)
    records = pd.read_csv(path)
    records.columns = [column.strip().lower() for column in records.columns]

    if "timestamp" not in records:
        raise ValueError("The file needs a 'timestamp' column.")

    if "lot_id" not in records and "lot_name" not in records:
        raise ValueError("The file needs a 'lot_id' or 'lot_name' column.")

    if "available" not in records and "occupied" not in records:
        raise ValueError("The file needs an 'available' or 'occupied' column.")

    init_db()
    db = connect()

    try:
        lots = {row["id"]: dict(row) for row in db.execute("SELECT id, name, total FROM lots")}
        ids_by_name = {lot["name"].lower(): lot_id for lot_id, lot in lots.items()}

        rows = []

        for line_number, record in enumerate(records.to_dict("records"), start=2):
            if "lot_id" in record and pd.notna(record["lot_id"]):
                lot_id = int(record["lot_id"])
            else:
                lot_id = ids_by_name.get(str(record.get("lot_name", "")).strip().lower())

            if lot_id not in lots:
                raise ValueError(f"Line {line_number}: unknown lot ({record.get('lot_id', record.get('lot_name'))}).")

            try:
                timestamp = pd.Timestamp(record["timestamp"]).to_pydatetime().isoformat(timespec="seconds")
            except (ValueError, TypeError):
                raise ValueError(f"Line {line_number}: can't read the timestamp '{record['timestamp']}'.") from None

            total = int(record["total"]) if pd.notna(record.get("total")) else lots[lot_id]["total"]

            if pd.notna(record.get("available")):
                available = int(record["available"])
            else:
                available = total - int(record["occupied"])

            if total <= 0 or not 0 <= available <= total:
                raise ValueError(f"Line {line_number}: open spaces must be between 0 and the lot's size.")

            rows.append((lot_id, timestamp, available, total))

        added = history_repository.add_many(db, rows, source="import")
        db.commit()
        return len(rows), added
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m prediction.import_history <file.csv>")
        sys.exit(1)

    try:
        read, added = import_history(sys.argv[1])
    except (ValueError, OSError) as error:
        print(f"Couldn't import: {error}")
        sys.exit(1)

    print(f"Read {read:,} readings, added {added:,} new ones ({read - added:,} were already there).")
    print("Retrain the prediction model to use them:  python -m prediction.model")

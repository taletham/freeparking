#gets the historical parking data the prediction model learns from, and turns it into the
#features the model uses.
#
#WHERE THE HISTORY COMES FROM (load_history):
#  - "database":  real counts in the availability_history table. the lots' sensors add to it as they
#                 report, and old records can be imported with:  python -m prediction.import_history file.csv
#  - "simulated": until there are real records, generate_history() SIMULATES a fall semester of hourly
#                 lot counts with realistic patterns (saved to prediction/data/parking_history.csv)
#  - "auto" (default): the database once it holds at least MIN_REAL_HISTORY_DAYS of history, else simulated
#
#either way the history ends up as the same hourly table, so everything after that is identical.

import os
import random
from datetime import date, datetime, timedelta

import pandas as pd

from data import data_file
from data.constants import PASS_TYPES
from data.lots import load_lots

HISTORY_FILE = os.path.join(os.path.dirname(__file__), "data", "parking_history.csv")

SEMESTER_START = date(2026, 8, 24) #a Monday (start of the SIMULATED semester)
SEMESTER_WEEKS = 16
MAX_HOURS_AHEAD = 3 #the model predicts 1, 2, and 3 hours into the future
MIN_REAL_HISTORY_DAYS = 14 #how much real history "auto" needs before it stops using simulated data

HISTORY_COLUMNS = ["timestamp", "lot_id", "pass_type", "total", "occupancy_rate", "event"]

#how full (0 = empty, 1 = full) each kind of lot usually is, for each hour 0-23
HOURLY_PATTERNS = {
    "Commuter": {
        "weekday": [.05, .05, .05, .05, .05, .06, .15, .40, .70, .88, .95, .97,
                    .95, .92, .85, .72, .55, .40, .30, .25, .18, .12, .08, .05],
        "weekend": [.05, .05, .05, .05, .05, .05, .05, .06, .10, .15, .20, .22,
                    .22, .20, .18, .15, .12, .10, .10, .08, .07, .06, .05, .05],
    },
    "Economy Commuter": {
        "weekday": [.03, .03, .03, .03, .03, .04, .08, .20, .40, .60, .72, .75,
                    .72, .68, .60, .48, .35, .25, .18, .14, .10, .07, .05, .04],
        "weekend": [.03, .03, .03, .03, .03, .03, .03, .04, .05, .07, .09, .10,
                    .10, .10, .09, .08, .07, .06, .05, .05, .04, .04, .03, .03],
    },
    "Standard": {
        "weekday": [.10, .10, .10, .10, .10, .12, .20, .45, .70, .85, .93, .97,
                    .98, .95, .90, .82, .72, .62, .55, .50, .42, .32, .22, .15],
        "weekend": [.10, .10, .10, .10, .10, .10, .10, .12, .20, .30, .40, .45,
                    .50, .50, .45, .40, .35, .35, .38, .40, .35, .28, .20, .15],
    },
    "Resident": {
        "weekday": [.92, .92, .92, .92, .92, .92, .90, .85, .78, .70, .65, .62,
                    .62, .63, .65, .70, .76, .82, .86, .88, .90, .91, .92, .92],
        "weekend": [.88, .88, .88, .88, .88, .88, .88, .87, .85, .80, .75, .72,
                    .70, .70, .72, .74, .76, .78, .80, .82, .84, .86, .87, .88],
    },
}

#fridays are lighter for lots people drive to for class
FRIDAY_FACTOR = {"Commuter": 0.82, "Economy Commuter": 0.80, "Standard": 0.90, "Resident": 1.0}

#lot ids follow the order in data_files/lots.txt:
#  1 East Lot, 2 Stadium West Lot, 3 Sanford Complex Lot, 4 Union Lot 150,
#  5 Frost Arena Lot, 6 13th Street Lot, 7 12th Avenue Lot, 8 McCrory Gardens Lot
FOOTBALL_LOTS = [1, 2, 3]
BASKETBALL_LOTS = [5, 4]
CONCERT_LOTS = [1]


#----- events -----

def event_affects(event, lot_id, when):
    #True if `event` makes lot `lot_id` busier during the hour starting at `when`.
    #people arrive about an hour early, so the hour before the event counts too.
    #works with the same event dicts the api returns (date, start_time, end_time, lot_ids)
    if lot_id not in event["lot_ids"] or when.date().isoformat() != event["date"]:
        return False

    start_hour = int(event["start_time"][:2])
    end_hour, end_minute = int(event["end_time"][:2]), int(event["end_time"][3:])
    last_hour = end_hour if end_minute > 0 else end_hour - 1

    return start_hour - 1 <= when.hour <= last_hour


def make_semester_events(rng):
    #home games and concerts during the simulated semester. "boost" = how much fuller the lot gets
    events = []

    def add(week, weekday, name, start, end, lots, boost):
        day = SEMESTER_START + timedelta(weeks=week - 1, days=weekday)
        events.append({"name": name, "date": day.isoformat(), "start_time": start,
                       "end_time": end, "lot_ids": lots, "boost": boost})

    for week in [2, 4, 6, 9, 11, 13]:
        add(week, 5, "Football Game", "13:00", "17:00", FOOTBALL_LOTS, 0.75)

    for week in range(10, SEMESTER_WEEKS + 1):
        add(week, 3, "Basketball Game", "19:00", "21:30", BASKETBALL_LOTS, 0.65)

    for week in rng.sample(range(1, SEMESTER_WEEKS + 1), 4):
        add(week, rng.choice([1, 2, 4]), "Concert", "18:30", "21:00", CONCERT_LOTS, 0.5)

    return events


#----- simulated history -----

def generate_history(seed=42):
    #one row per lot per hour for the whole semester
    rng = random.Random(seed)

    lots = load_lots(data_file("lots.txt"))
    for number, lot in enumerate(lots, start=1):
        lot["id"] = number

    events = make_semester_events(rng)
    rows = []

    for day_number in range(SEMESTER_WEEKS * 7):
        day = SEMESTER_START + timedelta(days=day_number)
        weekday = day.weekday()
        day_type = "weekend" if weekday >= 5 else "weekday"

        for lot in lots:
            pattern = HOURLY_PATTERNS[lot["pass_type"]][day_type]
            day_noise = rng.gauss(0, 0.07) #some days are just busier (weather, exams...)
            drift = 0 #random busy/quiet stretches that last a few hours, like real traffic

            #about 1 day in 8 is unusual (a big unscheduled event, construction, a snow day...).
            #these teach the model to trust live occupancy when a lot isn't following its usual pattern
            if rng.random() < 0.12:
                day_noise += rng.choice([-1, 1]) * rng.uniform(0.2, 0.45)

            for hour in range(24):
                drift = 0.75 * drift + rng.gauss(0, 0.06)
                when = datetime(day.year, day.month, day.day, hour)

                rate = pattern[hour]

                if weekday == 4:
                    rate *= FRIDAY_FACTOR[lot["pass_type"]]

                event_now = [event for event in events if event_affects(event, lot["id"], when)]

                for event in event_now:
                    rate += event["boost"] * (1 - rate) #fills most of the remaining space

                rate += day_noise + drift + rng.gauss(0, 0.03)
                rate = min(1.0, max(0.0, rate))

                rows.append({
                    "timestamp": when,
                    "lot_id": lot["id"],
                    "lot_name": lot["name"],
                    "pass_type": lot["pass_type"],
                    "total": lot["total"],
                    "occupied": round(rate * lot["total"]),
                    "occupancy_rate": round(rate, 4),
                    "event": int(bool(event_now)),
                })

    history = pd.DataFrame(rows)

    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    history.to_csv(HISTORY_FILE, index=False)
    return history


def load_simulated_history(regenerate=False):
    if regenerate or not os.path.exists(HISTORY_FILE):
        return generate_history()

    return pd.read_csv(HISTORY_FILE, parse_dates=["timestamp"])


#----- real history from the database -----

def load_database_history():
    #availability_history -> one row per lot per hour (the average of that hour's readings), with the
    #lot's pass type and whether an event affected it. empty table if there are no records yet
    from database.database import connect, init_db

    init_db()
    db = connect()

    try:
        readings = pd.read_sql_query(
            "SELECT h.lot_id, h.timestamp, h.available, h.total, l.pass_type "
            "FROM availability_history h JOIN lots l ON l.id = h.lot_id",
            db
        )
        events = [dict(row) for row in db.execute("SELECT * FROM events")]

        for event in events:
            event["lot_ids"] = [row[0] for row in db.execute(
                "SELECT lot_id FROM event_lots WHERE event_id = ?", (event["id"],)
            )]
    finally:
        db.close()

    if readings.empty:
        return pd.DataFrame(columns=HISTORY_COLUMNS)

    readings["timestamp"] = pd.to_datetime(readings["timestamp"]).dt.floor("h")
    readings["occupancy_rate"] = (1 - readings["available"] / readings["total"]).clip(0, 1)

    hourly = (
        readings.groupby(["lot_id", "timestamp"])
        .agg(pass_type=("pass_type", "first"), total=("total", "last"), occupancy_rate=("occupancy_rate", "mean"))
        .reset_index()
    )

    hourly["event"] = [
        int(any(event_affects(event, lot_id, when.to_pydatetime()) for event in events))
        for lot_id, when in zip(hourly["lot_id"], hourly["timestamp"])
    ]

    return hourly[HISTORY_COLUMNS]


def history_days(history):
    if history.empty:
        return 0

    return (history["timestamp"].max() - history["timestamp"].min()).total_seconds() / 86400


def load_history(source="auto", regenerate=False):
    #returns (history, source used). see the top of this file for the sources
    if source not in ("auto", "database", "simulated"):
        raise ValueError(f"unknown history source: {source}")

    if source in ("auto", "database"):
        history = load_database_history()

        if source == "database" or history_days(history) >= MIN_REAL_HISTORY_DAYS:
            return history, "database"

    return load_simulated_history(regenerate), "simulated"


#----- features -----

FEATURE_COLUMNS = [
    "target_hour",          #hour of the day being predicted (0-23)
    "target_day_of_week",   #0 = Monday ... 6 = Sunday
    "target_is_weekend",
    "hours_ahead",          #1, 2 or 3
    "occupancy_now",        #how full the lot is right now (0-1), from live data
    "event_at_target",      #1 if an event affects this lot at that hour
    "total",                #lot size
] + [f"pass_{pass_type}" for pass_type in PASS_TYPES] #which pass the lot requires (one-hot)


def feature_frame(base):
    #turns a table with columns pass_type, total, occupancy_now, target_time, hours_ahead,
    #event_at_target into the exact feature columns the model expects.
    #used for both training and predicting, so the two always match
    target_time = pd.to_datetime(base["target_time"])

    features = pd.DataFrame({
        "target_hour": target_time.dt.hour,
        "target_day_of_week": target_time.dt.day_of_week,
        "target_is_weekend": (target_time.dt.day_of_week >= 5).astype(int),
        "hours_ahead": base["hours_ahead"].astype(int),
        "occupancy_now": base["occupancy_now"].astype(float),
        "event_at_target": base["event_at_target"].astype(int),
        "total": base["total"].astype(int),
    })

    for pass_type in PASS_TYPES:
        features[f"pass_{pass_type}"] = (base["pass_type"] == pass_type).astype(int)

    return features[FEATURE_COLUMNS]


def build_training_samples(history):
    #pairs every hourly reading with the reading 1, 2 and 3 hours later for the same lot:
    #"the lot was X% full at 9:00 -> it was Y% full at 11:00".
    #pairs are matched by time, so hours missing from real data (a sensor was offline) are just skipped
    history = history[HISTORY_COLUMNS].copy()
    history["timestamp"] = pd.to_datetime(history["timestamp"])
    samples = []

    for hours_ahead in range(1, MAX_HOURS_AHEAD + 1):
        later = history[["lot_id", "timestamp", "occupancy_rate", "event"]].copy()
        later["timestamp"] = later["timestamp"] - pd.Timedelta(hours=hours_ahead) #line it up with "now"

        pairs = history.merge(later, on=["lot_id", "timestamp"], suffixes=("", "_later"))

        samples.append(pd.DataFrame({
            "time_now": pairs["timestamp"],
            "pass_type": pairs["pass_type"],
            "total": pairs["total"],
            "occupancy_now": pairs["occupancy_rate"],
            "target_time": pairs["timestamp"] + pd.Timedelta(hours=hours_ahead),
            "hours_ahead": hours_ahead,
            "event_at_target": pairs["event_later"],
            "target_occupancy": pairs["occupancy_rate_later"],
        }))

    return pd.concat(samples, ignore_index=True)

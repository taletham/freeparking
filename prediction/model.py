#random forest model that predicts how full a parking lot will be 1-3 hours from now (FR-4).
#
#train it (also prints how accurate it is):   python -m prediction.model
#  --source database    only learn from real history in the database
#  --source simulated   only learn from the simulated semester
#  (default: real history once there are at least 14 days of it, otherwise simulated - see data_processing.py)
#remake the simulated data and retrain:        python -m prediction.model --source simulated --new-data
#
#a running backend picks up a newly trained model by itself, and also retrains on its own
#every FREEPARKING_RETRAIN_INTERVAL_HOURS once there is real history (backend/services/scheduler.py)

import json
import os
import sys
from datetime import datetime, timedelta

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from prediction.data_processing import (
    FEATURE_COLUMNS, MAX_HOURS_AHEAD, build_training_samples, event_affects, feature_frame,
    history_days, load_history
)

MODEL_FILE = os.path.join(os.path.dirname(__file__), "parking_model.joblib")
METRICS_FILE = os.path.join(os.path.dirname(__file__), "model_metrics.json")

TEST_WEEKS = 3 #the last 3 weeks are held back to test the model on data it never saw...
TEST_FRACTION = 0.2 #...or the last 20% of the time span, if there's less than 6 weeks of history
MIN_TRAINING_SAMPLES = 200
ACCURACY_TOLERANCE = 0.10 #a prediction counts as "accurate" if it's within 10% of the lot's size


def make_model():
    return RandomForestRegressor(
        n_estimators=60,       #number of decision trees that vote
        max_depth=12,          #limits tree size so the saved model stays small and fast
        min_samples_leaf=15,   #each prediction is based on at least 15 past examples
        n_jobs=-1,             #use every CPU core
        random_state=42,       #same result every time it's trained
    )


def train(source="auto", regenerate_data=False, quiet=False):
    history, used_source = load_history(source, regenerate=regenerate_data)
    samples = build_training_samples(history)

    if len(samples) < MIN_TRAINING_SAMPLES:
        raise ValueError(
            f"Not enough history to train on ({len(samples)} examples, need at least {MIN_TRAINING_SAMPLES}). "
            "Import past records with: python -m prediction.import_history <file.csv>"
        )

    #train on the earlier data, test on the latest data (like predicting the future)
    first, last = samples["time_now"].min(), samples["time_now"].max()

    if history_days(history) >= TEST_WEEKS * 2 * 7:
        test_start = last - pd.Timedelta(weeks=TEST_WEEKS)
    else:
        test_start = last - (last - first) * TEST_FRACTION

    train_samples = samples[samples["time_now"] < test_start]
    test_samples = samples[samples["time_now"] >= test_start]

    model = make_model()
    model.fit(feature_frame(train_samples), train_samples["target_occupancy"])

    predicted = np.clip(model.predict(feature_frame(test_samples)), 0, 1)
    actual = test_samples["target_occupancy"].to_numpy()
    errors = np.abs(predicted - actual)

    metrics = {
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "data_source": used_source,
        "history_start": history["timestamp"].min().isoformat(),
        "history_end": history["timestamp"].max().isoformat(),
        "history_readings": len(history),
        "training_samples": len(train_samples),
        "test_samples": len(test_samples),
        "mean_absolute_error": round(float(mean_absolute_error(actual, predicted)), 4),
        "r2_score": round(float(r2_score(actual, predicted)), 4),
        "accuracy_within_10_percent": round(float((errors <= ACCURACY_TOLERANCE).mean()), 4),
        "feature_importance": {
            name: round(float(value), 4)
            for name, value in sorted(zip(FEATURE_COLUMNS, model.feature_importances_),
                                      key=lambda item: -item[1])
        },
    }

    #now that it's tested, train the final model on ALL the data
    final_model = make_model()
    final_model.fit(feature_frame(samples), samples["target_occupancy"])

    #write to a temporary file first, so a running backend never loads a half-written model
    temporary = MODEL_FILE + ".tmp"
    joblib.dump({"model": final_model, "features": FEATURE_COLUMNS}, temporary, compress=3)
    os.replace(temporary, MODEL_FILE)

    with open(METRICS_FILE, "w") as file:
        json.dump(metrics, file, indent=2)

    if not quiet:
        print_report(history, metrics)

    return metrics


def get_metrics():
    #the saved results of the last training run, or None if the model was never trained
    if not os.path.exists(METRICS_FILE):
        return None

    with open(METRICS_FILE) as file:
        return json.load(file)


def print_report(history, metrics):
    print(f"\nTrained on {len(history):,} hourly lot readings from {metrics['data_source']} history "
          f"({history['timestamp'].min():%b %d, %Y} - {history['timestamp'].max():%b %d, %Y}).")
    print(f"Tested on the most recent data ({metrics['test_samples']:,} predictions):")
    print(f"  accuracy (within 10% of lot size): {metrics['accuracy_within_10_percent']:.1%}"
          f"   <- NFR-3.3.3 requires at least 75%")
    print(f"  average error: {metrics['mean_absolute_error']:.1%} of lot size")
    print(f"  R^2 score: {metrics['r2_score']:.3f}  (1.0 = perfect)")
    print("  most important features:")

    for name, value in list(metrics["feature_importance"].items())[:5]:
        print(f"    {name:<20} {value:.1%}")

    print(f"\nSaved model to {MODEL_FILE}")


#----- using the model -----

_loaded = {"model": None, "modified": None}


def load_model():
    #loads the saved model and keeps it in memory. if the file changes (the model was retrained),
    #the new one is loaded on the next prediction
    if not os.path.exists(MODEL_FILE):
        raise FileNotFoundError("The prediction model hasn't been trained. Run: python -m prediction.model")

    modified = os.path.getmtime(MODEL_FILE)

    if _loaded["model"] is None or _loaded["modified"] != modified:
        _loaded["model"] = joblib.load(MODEL_FILE)["model"]
        _loaded["modified"] = modified

    return _loaded["model"]


def predict_availability(lot, now=None, hours=MAX_HOURS_AHEAD, events=()):
    #predicts open spaces in `lot` for each of the next `hours` hours.
    #lot: an api lot dict (needs id, pass_type, total, available). events: api event dicts
    #returns [{"time": "15:00", "available": 35}, ...] (same as ParkingClient.get_predictions)
    model = load_model()

    now = now or datetime.now()
    this_hour = now.replace(minute=0, second=0, microsecond=0)
    occupancy_now = 1 - lot["available"] / lot["total"] if lot["total"] else 1

    base = []

    for hours_ahead in range(1, hours + 1):
        target_time = this_hour + timedelta(hours=hours_ahead)

        base.append({
            "pass_type": lot["pass_type"],
            "total": lot["total"],
            "occupancy_now": occupancy_now,
            "target_time": target_time,
            "hours_ahead": min(hours_ahead, MAX_HOURS_AHEAD),
            "event_at_target": int(any(event_affects(event, lot["id"], target_time) for event in events)),
        })

    base = pd.DataFrame(base)
    occupancy = np.clip(model.predict(feature_frame(base)), 0, 1)

    return [
        {"time": row.target_time.strftime("%H:00"), "available": round(lot["total"] * (1 - rate))}
        for row, rate in zip(base.itertuples(), occupancy)
    ]


if __name__ == "__main__":
    chosen_source = "auto"

    if "--source" in sys.argv:
        chosen_source = sys.argv[sys.argv.index("--source") + 1]

    try:
        train(chosen_source, regenerate_data="--new-data" in sys.argv)
    except ValueError as error:
        print(error)
        sys.exit(1)

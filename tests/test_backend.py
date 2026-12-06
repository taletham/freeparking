#tests for the backend, the database tools, and the prediction pipeline.
#each test gets a brand new temporary database, so the real one is never touched.
#run them (from the project folder):   python -m unittest discover tests -v

import os
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["FREEPARKING_DB"] = os.path.join(self.temp_dir.name, "test.db")

        from backend import config
        from backend.main import app
        from backend.services import traffic_simulator

        self.config = config
        self.original_config = {name: getattr(config, name) for name in ["DEMO_MODE", "SENSOR_KEY", "BACKUP_DIR"]}
        config.SENSOR_KEY = "test-sensor-key"
        config.BACKUP_DIR = os.path.join(self.temp_dir.name, "backups")

        #pause the demo traffic simulation so lot numbers don't change in the middle of a test
        self.traffic_simulator = traffic_simulator
        self.original_step = traffic_simulator.SIMULATION_STEP_SECONDS
        traffic_simulator.SIMULATION_STEP_SECONDS = 10 ** 9

        self.client = TestClient(app)
        self.client.__enter__() #runs startup: creates and fills the database

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.traffic_simulator.SIMULATION_STEP_SECONDS = self.original_step

        for name, value in self.original_config.items():
            setattr(self.config, name, value)

        del os.environ["FREEPARKING_DB"]
        self.temp_dir.cleanup()

    def login(self, username="demo", password="password123"):
        response = self.client.post("/auth/login", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['token']}"}

    def admin(self):
        return self.login("admin", "admin123")

    def sensors(self, readings, key="test-sensor-key"):
        return self.client.post("/sensors/readings", json={"readings": readings}, headers={"X-Sensor-Key": key})

    @contextmanager
    def db(self):
        #direct access to the test database: commits and closes at the end of the `with` block
        db = sqlite3.connect(os.environ["FREEPARKING_DB"])
        db.row_factory = sqlite3.Row

        try:
            yield db
            db.commit()
        finally:
            db.close()


class AccountTests(BackendTestCase):
    def test_login_works_with_username_or_email(self):
        self.login("demo")
        self.login("DEMO@jacks.sdstate.edu")

    def test_wrong_password_is_rejected(self):
        response = self.client.post("/auth/login", json={"username": "demo", "password": "nope"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Incorrect username or password.")

    def test_too_many_wrong_passwords_locks_the_account(self):
        for _ in range(self.config.MAX_FAILED_LOGINS):
            self.client.post("/auth/login", json={"username": "demo", "password": "wrong"})

        response = self.client.post("/auth/login", json={"username": "demo", "password": "password123"})
        self.assertEqual(response.status_code, 429)
        self.assertIn("Too many wrong attempts", response.json()["detail"])

    def test_me_requires_login_and_hides_secrets(self):
        self.assertEqual(self.client.get("/users/me").status_code, 401)

        user = self.client.get("/users/me", headers=self.login()).json()
        self.assertEqual(user["username"], "demo")
        self.assertEqual(user["parking_pass"]["type"], "Commuter")
        self.assertNotIn("password_hash", user)
        self.assertNotIn("mfa_secret", user)

    def test_signup_rules(self):
        cases = [
            ({"username": "", "email": "a@b.com", "password": "longenough1"}, "Please fill in every field."),
            ({"username": "new", "email": "not-an-email", "password": "longenough1"}, "Please enter a valid email address."),
            ({"username": "new", "email": "a@b.com", "password": "short1"}, "Password must be at least 8 characters."),
            ({"username": "new", "email": "a@b.com", "password": "nonumbers"}, "Password must contain at least one letter and one number."),
            ({"username": "Demo", "email": "a@b.com", "password": "longenough1"}, "That username is already taken."),
        ]

        for body, message in cases:
            response = self.client.post("/auth/signup", json=body)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["detail"], message)

    def test_signup_logs_in(self):
        response = self.client.post("/auth/signup", json={
            "username": "newuser", "email": "new@jacks.sdstate.edu", "password": "longenough1"
        })
        self.assertEqual(response.status_code, 200)

        token = response.json()["token"]
        user = self.client.get("/users/me", headers={"Authorization": f"Bearer {token}"}).json()
        self.assertEqual(user["points"], 0)
        self.assertIsNone(user["parking_pass"])

    def test_logout_ends_the_session(self):
        headers = self.login()
        self.client.post("/auth/logout", headers=headers)
        self.assertEqual(self.client.get("/users/me", headers=headers).status_code, 401)

    def test_sessions_expire(self):
        headers = self.login()
        token = headers["Authorization"].split()[1]
        old = (datetime.now() - timedelta(days=self.config.SESSION_DAYS + 1)).isoformat(timespec="seconds")

        with self.db() as db:
            db.execute("UPDATE sessions SET created_at = ? WHERE token = ?", (old, token))

        self.assertEqual(self.client.get("/users/me", headers=headers).status_code, 401)

    def test_notification_preferences(self):
        headers = self.login()
        user = self.client.patch("/users/me/notification-preferences", json={"rewards": True}, headers=headers).json()
        self.assertTrue(user["notification_preferences"]["rewards"])
        self.assertTrue(user["notification_preferences"]["events"]) #unchanged

    def test_parking_pass(self):
        headers = self.login()
        next_year = (date.today() + timedelta(days=365)).isoformat()

        user = self.client.put("/users/me/parking-pass", json={"type": "Resident", "expiration_date": next_year},
                               headers=headers).json()
        self.assertEqual(user["parking_pass"], {"type": "Resident", "expiration_date": next_year})

        expired = self.client.put("/users/me/parking-pass", json={"type": "Resident", "expiration_date": "2000-01-01"},
                                  headers=headers)
        self.assertEqual(expired.status_code, 400)

        user = self.client.put("/users/me/parking-pass", json={"type": None}, headers=headers).json()
        self.assertIsNone(user["parking_pass"])


class MfaTests(BackendTestCase):
    def test_setup_login_and_turn_off(self):
        from backend.security import totp_code

        headers = self.login()
        secret = self.client.post("/users/me/mfa/setup", headers=headers).json()["secret"]

        wrong = self.client.post("/users/me/mfa/enable", json={"code": "000000"}, headers=headers)
        self.assertEqual(wrong.status_code, 400)

        user = self.client.post("/users/me/mfa/enable", json={"code": totp_code(secret)}, headers=headers).json()
        self.assertTrue(user["mfa_enabled"])

        #logging in now needs the code too
        first_step = self.client.post("/auth/login", json={"username": "demo", "password": "password123"}).json()
        self.assertTrue(first_step["mfa_required"])
        self.assertNotIn("token", first_step)

        #the half-finished login can't be used as a session
        pending = {"Authorization": f"Bearer {first_step['mfa_token']}"}
        self.assertEqual(self.client.get("/users/me", headers=pending).status_code, 401)

        bad = self.client.post("/auth/login/mfa", json={"mfa_token": first_step["mfa_token"], "code": "123456"})
        self.assertEqual(bad.status_code, 401)

        done = self.client.post("/auth/login/mfa", json={"mfa_token": first_step["mfa_token"], "code": totp_code(secret)})
        self.assertEqual(done.status_code, 200)

        new_headers = {"Authorization": f"Bearer {done.json()['token']}"}
        user = self.client.post("/users/me/mfa/disable", json={"code": totp_code(secret)}, headers=new_headers).json()
        self.assertFalse(user["mfa_enabled"])

    def test_totp_matches_the_standard(self):
        #RFC 6238 test vector: secret "12345678901234567890", time 59 -> 287082 (last 6 digits of 94287082)
        import base64
        from backend.security import totp_code

        secret = base64.b32encode(b"12345678901234567890").decode()
        self.assertEqual(totp_code(secret, 59), "287082")


class ParkingTests(BackendTestCase):
    def test_lots_have_everything_the_app_needs(self):
        lots = self.client.get("/lots").json()
        self.assertEqual(len(lots), 8)

        for key in ["id", "name", "available", "total", "reward_points", "pass_type", "x", "y", "width", "height",
                    "last_updated", "data_stale"]:
            self.assertIn(key, lots[0])

    def test_recommended_lot_is_the_emptiest_without_a_destination(self):
        lots = self.client.get("/lots").json()
        best = self.client.get("/lots/recommended", params={"limit": 1}).json()[0]
        self.assertEqual(best["id"], max(lots, key=lambda lot: lot["available"] / lot["total"])["id"])

    def test_recommendations_use_the_destination(self):
        lots = self.client.get("/lots/recommended", params={"limit": 8, "destination": "Frost Arena"}).json()

        self.assertTrue(all("walk_minutes" in lot for lot in lots))
        frost_lot = next(lot for lot in lots if lot["name"] == "Frost Arena Lot")
        far_lot = next(lot for lot in lots if lot["name"] == "McCrory Gardens Lot")
        self.assertLess(frost_lot["walk_minutes"], far_lot["walk_minutes"])

        unknown = self.client.get("/lots/recommended", params={"destination": "Hogwarts"})
        self.assertEqual(unknown.status_code, 404)

    def test_recommendations_put_the_users_pass_first_and_skip_full_lots(self):
        self.sensors([{"lot_id": 2, "available": 0}]) #Stadium West Lot (Commuter) is full

        lots = self.client.get("/lots/recommended", params={"limit": 8}, headers=self.login()).json() #Commuter pass
        self.assertNotIn(2, [lot["id"] for lot in lots])
        self.assertEqual(lots[0]["pass_type"], "Commuter")

        matches = [lot["matches_pass"] for lot in lots]
        self.assertEqual(matches, sorted(matches, reverse=True)) #all matching lots come before the others

    def test_predictions(self):
        response = self.client.get("/lots/1/predictions", params={"hours": 3})

        if response.status_code == 503:
            self.skipTest("prediction model not trained (python -m prediction.model)")

        predictions = response.json()
        self.assertEqual(len(predictions), 3)
        self.assertTrue(all(0 <= p["available"] <= 1200 for p in predictions))
        self.assertEqual(self.client.get("/lots/1/predictions", params={"hours": 99}).status_code, 400)

    def test_unknown_lot(self):
        response = self.client.get("/lots/999/predictions")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "That lot doesn't exist.")

    def test_check_in_gives_points_once_every_few_hours(self):
        headers = self.login()
        before = self.client.get("/users/me", headers=headers).json()["points"]

        result = self.client.post("/lots/1/check-in", headers=headers).json()
        self.assertEqual(result["user"]["points"], before + result["points_earned"])

        again = self.client.post("/lots/2/check-in", headers=headers)
        self.assertEqual(again.status_code, 400)
        self.assertIn("already checked in", again.json()["detail"])

    def test_buildings(self):
        names = [building["name"] for building in self.client.get("/buildings").json()]
        self.assertIn("Frost Arena", names)

    def test_events_are_upcoming_with_lots_and_location(self):
        events = self.client.get("/events").json()
        self.assertEqual(len(events), 4)
        self.assertEqual(events[0]["lot_ids"], [1, 2, 3])
        self.assertEqual(events[0]["location"], "Dana J. Dykhouse Stadium")
        self.assertEqual(events, sorted(events, key=lambda e: (e["date"], e["start_time"])))

    def test_responses_are_compressed_for_slow_networks(self):
        response = self.client.get("/buildings", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(response.headers.get("content-encoding"), "gzip")


class SensorTests(BackendTestCase):
    def test_sensor_key_is_required(self):
        self.assertEqual(self.sensors([{"lot_id": 1, "available": 5}], key="wrong").status_code, 401)

        self.config.SENSOR_KEY = ""
        self.assertEqual(self.sensors([{"lot_id": 1, "available": 5}]).status_code, 503)

    def test_occupancy_readings_update_the_lot_and_history(self):
        response = self.sensors([{"lot_id": 1, "available": 512}])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()[0]["available"], 512)
        self.assertFalse(response.json()[0]["data_stale"])

        lot = next(lot for lot in self.client.get("/lots").json() if lot["id"] == 1)
        self.assertEqual(lot["available"], 512)

        with self.db() as db:
            history = db.execute("SELECT * FROM availability_history WHERE lot_id = 1").fetchall()

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["available"], 512)

    def test_gate_counters(self):
        self.sensors([{"lot_id": 4, "available": 100}])
        lot = self.sensors([{"lot_id": 4, "entered": 7, "exited": 2}]).json()[0]
        self.assertEqual(lot["available"], 95)

    def test_counts_stay_within_the_lot(self):
        lot = self.sensors([{"lot_id": 4, "available": 9999}]).json()[0]
        self.assertEqual(lot["available"], lot["total"])

    def test_old_readings_dont_replace_newer_ones(self):
        self.sensors([{"lot_id": 1, "available": 300}])
        old = (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds")

        self.sensors([{"lot_id": 1, "available": 900, "time": old}])
        lot = next(lot for lot in self.client.get("/lots").json() if lot["id"] == 1)
        self.assertEqual(lot["available"], 300)

    def test_bad_readings_change_nothing(self):
        before = next(lot for lot in self.client.get("/lots").json() if lot["id"] == 1)["available"]
        future = (datetime.now() + timedelta(hours=1)).isoformat()

        cases = [
            [{"lot_id": 1, "available": 5}, {"lot_id": 999, "available": 5}],
            [{"lot_id": 1}],
            [{"lot_id": 1, "available": 5, "entered": 1}],
            [{"lot_id": 1, "available": -1}],
            [{"lot_id": 1, "available": 5, "time": future}],
            [],
        ]

        for readings in cases:
            self.assertIn(self.sensors(readings).status_code, (400, 404), readings)

        after = next(lot for lot in self.client.get("/lots").json() if lot["id"] == 1)["available"]
        self.assertEqual(before, after)

    def test_lots_without_recent_data_are_marked_stale(self):
        old = (datetime.now() - timedelta(minutes=self.config.SENSOR_STALE_MINUTES + 5)).isoformat(timespec="seconds")

        with self.db() as db:
            db.execute("UPDATE lots SET last_updated = ? WHERE id = 3", (old,))

        lot = next(lot for lot in self.client.get("/lots").json() if lot["id"] == 3)
        self.assertTrue(lot["data_stale"])


class NotificationTests(BackendTestCase):
    def inbox(self, headers):
        return self.client.get("/users/me/notifications", headers=headers).json()

    def test_usual_lot_almost_full_alert(self):
        headers = self.login()
        self.sensors([{"lot_id": 1, "available": 1000}])
        self.client.post("/lots/1/check-in", headers=headers) #lot 1 is now one of demo's usual lots

        self.sensors([{"lot_id": 1, "available": 50}]) #below 20% open
        inbox = self.inbox(headers)
        self.assertEqual(inbox["unread"], 1)
        self.assertEqual(inbox["notifications"][0]["type"], "lot_full")
        self.assertIn("East Lot", inbox["notifications"][0]["message"])

        #it doesn't repeat while the lot stays full, or right after it bounces back
        self.sensors([{"lot_id": 1, "available": 40}])
        self.sensors([{"lot_id": 1, "available": 1000}])
        self.sensors([{"lot_id": 1, "available": 30}])
        self.assertEqual(self.inbox(headers)["unread"], 1)

        #admin never parked there
        self.assertEqual(self.inbox(self.admin())["unread"], 0)

    def test_new_events_and_rewards_respect_preferences(self):
        headers = self.login() #demo: event alerts on, reward alerts off
        admin = self.admin()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()

        self.client.post("/admin/events", json={"name": "Concert", "location": "Frost Arena", "date": tomorrow,
                                                "start_time": "19:00", "end_time": "21:00", "lot_ids": [5]},
                         headers=admin)
        self.client.post("/admin/rewards", json={"name": "Sticker", "description": "", "points_required": 5},
                         headers=admin)

        types = [n["type"] for n in self.inbox(headers)["notifications"]]
        self.assertEqual(types, ["events"])
        self.assertIn("7:00 PM", self.inbox(headers)["notifications"][0]["message"])

        inbox = self.client.post("/users/me/notifications/read", headers=headers).json()
        self.assertEqual(inbox["unread"], 0)


class RewardTests(BackendTestCase):
    def test_redeem_and_history(self):
        headers = self.login() #demo starts with 120 points
        rewards = self.client.get("/rewards").json()

        too_expensive = self.client.post(f"/rewards/{rewards[-1]['id']}/redeem", headers=headers)
        self.assertEqual(too_expensive.status_code, 400)
        self.assertEqual(too_expensive.json()["detail"], "You need 180 more points for that reward.")

        redemption = self.client.post(f"/rewards/{rewards[0]['id']}/redeem", headers=headers).json()
        self.assertEqual(redemption["points_spent"], 50)
        self.assertEqual(self.client.get("/users/me", headers=headers).json()["points"], 70)
        self.assertEqual(len(self.client.get("/users/me/redemptions", headers=headers).json()), 1)


class AdminTests(BackendTestCase):
    def test_non_admins_are_blocked(self):
        headers = self.login("demo")

        self.assertEqual(self.client.patch("/admin/lots/1", json={"total": 5}, headers=headers).status_code, 403)
        self.assertEqual(self.client.delete("/admin/events/1", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/admin/model", headers=headers).status_code, 403)

    def test_update_lot_total_and_pass_type(self):
        headers = self.admin()

        lot = self.client.patch("/admin/lots/4", json={"total": 10, "pass_type": "Resident"}, headers=headers).json()
        self.assertEqual(lot["total"], 10)
        self.assertLessEqual(lot["available"], 10) #open spaces capped to the new total
        self.assertEqual(lot["pass_type"], "Resident")

        bad = self.client.patch("/admin/lots/4", json={"pass_type": "VIP"}, headers=headers)
        self.assertEqual(bad.status_code, 400)

    def test_add_edit_and_delete_events(self):
        headers = self.admin()

        event = self.client.post("/admin/events", json={
            "name": "Concert", "location": "Frost Arena", "date": "2099-01-01",
            "start_time": "19:00", "end_time": "22:00", "lot_ids": [1, 5]
        }, headers=headers).json()
        self.assertIn(event["id"], [e["id"] for e in self.client.get("/events").json()])

        edited = self.client.put(f"/admin/events/{event['id']}", json={
            "name": "Big Concert", "location": "Frost Arena", "date": "2099-01-02",
            "start_time": "18:00", "end_time": "22:00", "lot_ids": [5]
        }, headers=headers).json()
        self.assertEqual((edited["name"], edited["date"], edited["lot_ids"]), ("Big Concert", "2099-01-02", [5]))

        bad_time = self.client.put(f"/admin/events/{event['id']}", json={
            "name": "X", "date": "2099-01-01", "start_time": "22:00", "end_time": "19:00", "lot_ids": [1]
        }, headers=headers)
        self.assertEqual(bad_time.json()["detail"], "The event has to end after it starts.")

        self.assertEqual(self.client.delete(f"/admin/events/{event['id']}", headers=headers).status_code, 200)
        self.assertNotIn(event["id"], [e["id"] for e in self.client.get("/events").json()])
        self.assertEqual(self.client.delete(f"/admin/events/{event['id']}", headers=headers).status_code, 404)

    def test_add_edit_and_delete_rewards(self):
        headers = self.admin()

        reward = self.client.post("/admin/rewards", json={
            "name": "Sticker", "description": "A sticker", "points_required": 10
        }, headers=headers).json()
        self.assertEqual(self.client.get("/rewards").json()[0]["id"], reward["id"]) #cheapest first

        edited = self.client.put(f"/admin/rewards/{reward['id']}", json={
            "name": "Sticker pack", "description": "Three stickers", "points_required": 25
        }, headers=headers).json()
        self.assertEqual(edited["points_required"], 25)

        self.client.delete(f"/admin/rewards/{reward['id']}", headers=headers)
        self.assertNotIn(reward["id"], [r["id"] for r in self.client.get("/rewards").json()])

    def test_model_status(self):
        status = self.client.get("/admin/model", headers=self.admin()).json()
        self.assertEqual(status["history"]["readings"], 0)
        self.assertIn("training", status)

    def test_wrong_types_give_a_friendly_message(self):
        response = self.client.patch("/admin/lots/1", json={"total": "lots"}, headers=self.admin())
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "Please check the values you entered.")


class DatabaseToolTests(BackendTestCase):
    def test_backup(self):
        from database.backup import make_backup

        paths = [make_backup(keep=2) for _ in range(3)]
        self.assertEqual(len(os.listdir(self.config.BACKUP_DIR)), 2) #only the newest 2 are kept

        backup = sqlite3.connect(paths[-1])

        try:
            self.assertEqual(backup.execute("SELECT COUNT(*) FROM lots").fetchone()[0], 8)
        finally:
            backup.close()

    def test_create_admin(self):
        from database.create_admin import create_admin

        create_admin("boss", "boss@sdstate.edu", "goodpass1")
        self.assertTrue(self.client.get("/users/me", headers=self.login("boss", "goodpass1")).json()["is_admin"])

    def test_live_mode_has_no_demo_data_or_simulation(self):
        from database.database import init_db

        self.config.DEMO_MODE = False
        init_db(reset=True)

        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM lots").fetchone()[0], 8)

        self.traffic_simulator.SIMULATION_STEP_SECONDS = 0.001
        before = self.client.get("/lots").json()
        self.assertEqual(before, self.client.get("/lots").json()) #nothing moves without sensors

    def test_old_database_gives_a_clear_message(self):
        from database.database import init_db

        with self.db() as db:
            db.execute("PRAGMA user_version = 1")

        with self.assertRaises(RuntimeError):
            init_db()


class PredictionPipelineTests(BackendTestCase):
    def write_csv(self, days=20):
        #hourly readings for two lots, busier in the middle of the day
        path = os.path.join(self.temp_dir.name, "records.csv")
        start = datetime(2026, 9, 1)

        with open(path, "w") as file:
            file.write("timestamp,lot_name,occupied\n")

            for hour in range(days * 24):
                when = start + timedelta(hours=hour)
                busy = 0.9 if 9 <= when.hour <= 15 else 0.2
                file.write(f"{when.isoformat()},East Lot,{int(1200 * busy)}\n")
                file.write(f"{when.isoformat()},Union Lot 150,{int(150 * busy)}\n")

        return path

    def test_import_history(self):
        from prediction.import_history import import_history

        path = self.write_csv(days=2)
        self.assertEqual(import_history(path), (96, 96))
        self.assertEqual(import_history(path), (96, 0)) #importing again adds nothing

        status = self.client.get("/admin/model", headers=self.admin()).json()
        self.assertEqual(status["history"]["readings"], 96)

        bad = os.path.join(self.temp_dir.name, "bad.csv")

        with open(bad, "w") as file:
            file.write("timestamp,lot_name,occupied\n2026-09-01T08:00:00,Nowhere Lot,5\n")

        with self.assertRaises(ValueError):
            import_history(bad)

    def test_hourly_history_from_sensor_readings(self):
        from prediction.data_processing import load_database_history

        with self.db() as db:
            db.execute("INSERT INTO availability_history (lot_id, timestamp, available, total) "
                       "VALUES (4, '2026-09-01T08:00:00', 100, 150), (4, '2026-09-01T08:30:00', 50, 150)")

        history = load_database_history()
        self.assertEqual(len(history), 1)
        self.assertAlmostEqual(history.iloc[0]["occupancy_rate"], 0.5) #average of 1/3 and 2/3 full

    def test_training_on_real_history(self):
        from prediction import model
        from prediction.import_history import import_history

        model_file, metrics_file = model.MODEL_FILE, model.METRICS_FILE
        model.MODEL_FILE = os.path.join(self.temp_dir.name, "model.joblib")
        model.METRICS_FILE = os.path.join(self.temp_dir.name, "metrics.json")

        try:
            import_history(self.write_csv(days=20))
            metrics = model.train(source="auto", quiet=True)

            self.assertEqual(metrics["data_source"], "database") #20 days is enough to stop using simulated data
            self.assertGreater(metrics["accuracy_within_10_percent"], 0.75)

            lot = {"id": 1, "pass_type": "Economy Commuter", "total": 1200, "available": 960}
            predictions = model.predict_availability(lot, datetime(2026, 9, 25, 8, 0), 3)
            self.assertLess(predictions[-1]["available"], 400) #learned that it fills up by late morning
        finally:
            model.MODEL_FILE, model.METRICS_FILE = model_file, metrics_file
            model._loaded["model"] = None

    def test_not_enough_history(self):
        from prediction import model

        with self.assertRaises(ValueError):
            model.train(source="database", quiet=True)


if __name__ == "__main__":
    unittest.main()

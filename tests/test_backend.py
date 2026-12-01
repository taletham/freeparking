#tests for the FastAPI backend. each test gets a brand new temporary database.
#run them (from the project folder):   python -m unittest tests.test_backend -v

import os
import tempfile
import unittest

from fastapi.testclient import TestClient


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["FREEPARKING_DB"] = os.path.join(self.temp_dir.name, "test.db")

        from backend.main import app
        from backend.services import traffic_simulator

        #pause the demo traffic simulation so lot numbers don't change in the middle of a test
        self.traffic_simulator = traffic_simulator
        self.original_step = traffic_simulator.SIMULATION_STEP_SECONDS
        traffic_simulator.SIMULATION_STEP_SECONDS = 10 ** 9

        self.client = TestClient(app)
        self.client.__enter__() #runs startup: creates and fills the database

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.traffic_simulator.SIMULATION_STEP_SECONDS = self.original_step
        del os.environ["FREEPARKING_DB"]
        self.temp_dir.cleanup()

    def login(self, username="demo", password="password123"):
        response = self.client.post("/auth/login", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['token']}"}


class AccountTests(BackendTestCase):
    def test_login_works_with_username_or_email(self):
        self.login("demo")
        self.login("DEMO@jacks.sdstate.edu")

    def test_wrong_password_is_rejected(self):
        response = self.client.post("/auth/login", json={"username": "demo", "password": "nope"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Incorrect username or password.")

    def test_me_requires_login_and_hides_password(self):
        self.assertEqual(self.client.get("/users/me").status_code, 401)

        user = self.client.get("/users/me", headers=self.login()).json()
        self.assertEqual(user["username"], "demo")
        self.assertEqual(user["parking_pass"]["type"], "Commuter")
        self.assertNotIn("password_hash", user)

    def test_signup_rules(self):
        cases = [
            ({"username": "", "email": "a@b.com", "password": "longenough"}, "Please fill in every field."),
            ({"username": "new", "email": "not-an-email", "password": "longenough"}, "Please enter a valid email address."),
            ({"username": "new", "email": "a@b.com", "password": "short"}, "Password must be at least 8 characters."),
            ({"username": "Demo", "email": "a@b.com", "password": "longenough"}, "That username is already taken."),
        ]

        for body, message in cases:
            response = self.client.post("/auth/signup", json=body)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["detail"], message)

    def test_signup_logs_in(self):
        response = self.client.post("/auth/signup", json={
            "username": "newuser", "email": "new@jacks.sdstate.edu", "password": "longenough"
        })
        self.assertEqual(response.status_code, 200)

        token = response.json()["token"]
        user = self.client.get("/users/me", headers={"Authorization": f"Bearer {token}"}).json()
        self.assertEqual(user["points"], 0)

    def test_logout_ends_the_session(self):
        headers = self.login()
        self.client.post("/auth/logout", headers=headers)
        self.assertEqual(self.client.get("/users/me", headers=headers).status_code, 401)

    def test_notification_preferences(self):
        headers = self.login()
        user = self.client.patch("/users/me/notification-preferences", json={"rewards": True}, headers=headers).json()
        self.assertTrue(user["notification_preferences"]["rewards"])
        self.assertTrue(user["notification_preferences"]["events"]) #unchanged


class ParkingTests(BackendTestCase):
    def test_lots_have_everything_the_app_needs(self):
        lots = self.client.get("/lots").json()
        self.assertEqual(len(lots), 8)

        for key in ["id", "name", "available", "total", "reward_points", "pass_type", "x", "y", "width", "height"]:
            self.assertIn(key, lots[0])

    def test_recommended_lot_is_the_emptiest(self):
        lots = self.client.get("/lots").json()
        best = self.client.get("/lots/recommended", params={"limit": 1}).json()[0]
        self.assertEqual(best["id"], max(lots, key=lambda lot: lot["available"] / lot["total"])["id"])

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

    def test_check_in_gives_points(self):
        headers = self.login()
        before = self.client.get("/users/me", headers=headers).json()["points"]

        result = self.client.post("/lots/1/check-in", headers=headers).json()
        self.assertEqual(result["user"]["points"], before + result["points_earned"])

    def test_events_are_upcoming_with_lots(self):
        events = self.client.get("/events").json()
        self.assertEqual(len(events), 4)
        self.assertEqual(events[0]["lot_ids"], [1, 2, 3])
        self.assertEqual(events, sorted(events, key=lambda e: (e["date"], e["start_time"])))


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
        response = self.client.patch("/admin/lots/1", json={"total": 5}, headers=self.login("demo"))
        self.assertEqual(response.status_code, 403)

    def test_update_lot_total_and_pass_type(self):
        headers = self.login("admin", "admin123")

        lot = self.client.patch("/admin/lots/4", json={"total": 10, "pass_type": "Resident"}, headers=headers).json()
        self.assertEqual(lot["total"], 10)
        self.assertLessEqual(lot["available"], 10) #open spaces capped to the new total
        self.assertEqual(lot["pass_type"], "Resident")

        bad = self.client.patch("/admin/lots/4", json={"pass_type": "VIP"}, headers=headers)
        self.assertEqual(bad.status_code, 400)

    def test_add_event_and_reward(self):
        headers = self.login("admin", "admin123")

        event = self.client.post("/admin/events", json={
            "name": "Concert", "date": "2099-01-01", "start_time": "19:00", "end_time": "22:00", "lot_ids": [1, 5]
        }, headers=headers).json()
        self.assertIn(event["id"], [e["id"] for e in self.client.get("/events").json()])

        bad_time = self.client.post("/admin/events", json={
            "name": "X", "date": "2099-01-01", "start_time": "22:00", "end_time": "19:00", "lot_ids": [1]
        }, headers=headers)
        self.assertEqual(bad_time.json()["detail"], "The event has to end after it starts.")

        reward = self.client.post("/admin/rewards", json={
            "name": "Sticker", "description": "A sticker", "points_required": 10
        }, headers=headers).json()
        self.assertEqual(self.client.get("/rewards").json()[0]["id"], reward["id"]) #cheapest first

    def test_wrong_types_give_a_friendly_message(self):
        headers = self.login("admin", "admin123")
        response = self.client.patch("/admin/lots/1", json={"total": "lots"}, headers=headers)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "Please check the values you entered.")


if __name__ == "__main__":
    unittest.main()

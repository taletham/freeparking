#fake backend for the demo. it keeps everything in memory (it resets when the app restarts)
#but follows the same rules the real backend should, so the screens behave the same either way.
#everything returned is a copy, just like data coming back from a real server.

import copy
import random
import time
from datetime import date, datetime, timedelta

from data.lots import load_lots
from api.base_client import ParkingClient, ApiError, PASS_TYPES
from api.mock_data import USERS, EVENTS, REWARDS

#----- MOCK live parking data -----
#the real backend will get live counts from the lots. to demo that, the mock moves
#cars in and out of every lot over time. ctrl+R in the app switches between these modes:
SIMULATION_STEP_SECONDS = 2
TRAFFIC_MODES = ["normal", "rush hour", "leaving"]
TRAFFIC_TREND = {"normal": 0, "rush hour": -1, "leaving": 1} #which way open spaces drift
RANDOM_SWING = 0.01 #each step, each lot randomly changes by up to 1% of its spaces
TREND_SPEED = 0.03 #rush hour / leaving: an extra 3% of spaces per step


class MockClient(ParkingClient):
    def __init__(self):
        self.lots = load_lots("data_files/lots.txt")

        for number, lot in enumerate(self.lots, start=1):
            lot["id"] = number

        self.users = copy.deepcopy(USERS)
        self.rewards = copy.deepcopy(REWARDS)
        self.redemptions = []
        self.current_user_id = None

        self.traffic_mode = "normal"
        self.last_simulated = time.monotonic()

        today = date.today()
        self.events = []

        for event in copy.deepcopy(EVENTS):
            event["date"] = (today + timedelta(days=event.pop("days_from_today"))).isoformat()
            self.events.append(event)

    #----- live traffic simulation (mock only, not part of ParkingClient) -----

    def set_traffic_mode(self, mode):
        self._simulate_traffic() #finish the old mode up to now first
        self.traffic_mode = mode

    def next_traffic_mode(self):
        index = TRAFFIC_MODES.index(self.traffic_mode)
        self.set_traffic_mode(TRAFFIC_MODES[(index + 1) % len(TRAFFIC_MODES)])
        return self.traffic_mode

    def _simulate_traffic(self):
        #moves cars in/out for every SIMULATION_STEP_SECONDS that passed since the last call.
        #runs whenever lot data is read, so no background thread is needed
        now = time.monotonic()
        steps = int((now - self.last_simulated) / SIMULATION_STEP_SECONDS)

        if steps <= 0:
            return

        self.last_simulated += steps * SIMULATION_STEP_SECONDS
        trend = TRAFFIC_TREND[self.traffic_mode]

        for _ in range(min(steps, 30)): #cap it so a long pause doesn't empty every lot
            for lot in self.lots:
                swing = max(1, round(lot["total"] * RANDOM_SWING))
                change = random.randint(-swing, swing)
                change += trend * max(1, round(lot["total"] * TREND_SPEED))

                lot["available"] = max(0, min(lot["total"], lot["available"] + change))

    #----- helpers -----

    def _public_user(self, user):
        public = copy.deepcopy(user)
        public.pop("password") #never send the password back
        return public

    def _logged_in_user(self):
        for user in self.users:
            if user["id"] == self.current_user_id:
                return user

        raise ApiError("Please log in first.")

    def _admin_user(self):
        user = self._logged_in_user()

        if not user["is_admin"]:
            raise ApiError("Only administrators can do that.")

        return user

    def _find_lot(self, lot_id):
        for lot in self.lots:
            if lot["id"] == lot_id:
                return lot

        raise ApiError("That lot doesn't exist.")

    def _reward_points(self, lot):
        #emptier lots give points, to move traffic away from busy lots
        percent_open = lot["available"] / lot["total"] if lot["total"] else 0

        if percent_open >= 0.5:
            return 20

        if percent_open >= 0.4:
            return 10

        return 0

    def _lot_for_client(self, lot):
        result = copy.deepcopy(lot)
        result["reward_points"] = self._reward_points(lot)
        return result

    #----- accounts -----

    def login(self, username, password):
        username = username.strip().lower()

        if not username or not password:
            raise ApiError("Please enter your username and password.")

        for user in self.users:
            matches_name = username in (user["username"].lower(), user["email"].lower())

            if matches_name and user["password"] == password:
                self.current_user_id = user["id"]
                return self._public_user(user)

        raise ApiError("Incorrect username or password.")

    def signup(self, username, email, password):
        username = username.strip()
        email = email.strip()

        if not username or not email or not password:
            raise ApiError("Please fill in every field.")

        if "@" not in email or "." not in email.split("@")[-1]:
            raise ApiError("Please enter a valid email address.")

        if len(password) < 8:
            raise ApiError("Password must be at least 8 characters.")

        for user in self.users:
            if user["username"].lower() == username.lower():
                raise ApiError("That username is already taken.")

            if user["email"].lower() == email.lower():
                raise ApiError("An account with that email already exists.")

        user = {
            "id": max(user["id"] for user in self.users) + 1,
            "username": username,
            "email": email,
            "password": password,
            "points": 0,
            "is_admin": False,
            "parking_pass": None,
            "notification_preferences": {"lot_full": True, "events": True, "rewards": True},
        }

        self.users.append(user)
        self.current_user_id = user["id"]
        return self._public_user(user)

    def logout(self):
        self.current_user_id = None

    def get_current_user(self):
        return self._public_user(self._logged_in_user())

    def update_notification_preferences(self, preferences):
        user = self._logged_in_user()
        user["notification_preferences"].update(preferences)
        return self._public_user(user)

    #----- parking -----

    def get_lots(self):
        self._simulate_traffic()
        return [self._lot_for_client(lot) for lot in self.lots]

    def get_recommended_lots(self, limit=3):
        #MOCK scoring: the emptiest lots (by percent open) are recommended first
        self._simulate_traffic()
        open_lots = [lot for lot in self.lots if lot["available"] > 0]

        ranked = sorted(
            open_lots,
            key=lambda lot: lot["available"] / lot["total"],
            reverse=True
        )

        return [self._lot_for_client(lot) for lot in ranked[:limit]]

    def get_predictions(self, lot_id, hours=3):
        #uses the random forest model in prediction/ (FR-4). the real backend should call the
        #same predict_availability() function from its prediction service
        self._simulate_traffic()
        lot = self._find_lot(lot_id)

        try:
            from prediction.model import predict_availability #imported here so the app starts fast
            return predict_availability(lot, datetime.now(), hours, self.events)
        except (ImportError, FileNotFoundError) as error:
            print(f"[prediction] model not available ({error}), using the simple estimate")

        #fallback if the model isn't trained: every lot fills up a bit each hour
        fullness = 1 - lot["available"] / lot["total"]
        spaces_lost_per_hour = round(lot["total"] * (0.04 + 0.08 * fullness))

        now = datetime.now()
        predictions = []

        for hour in range(1, hours + 1):
            time = now + timedelta(hours=hour)

            predictions.append({
                "time": time.strftime("%H:00"),
                "available": max(0, lot["available"] - spaces_lost_per_hour * hour)
            })

        return predictions

    def check_in(self, lot_id):
        user = self._logged_in_user()
        self._simulate_traffic()
        lot = self._find_lot(lot_id)

        if lot["available"] <= 0:
            raise ApiError("Sorry, this lot is full.")

        points = self._reward_points(lot)

        lot["available"] -= 1
        user["points"] += points

        return {"points_earned": points, "user": self._public_user(user)}

    #----- events -----

    def get_events(self):
        today = date.today().isoformat()

        upcoming = [event for event in self.events if event["date"] >= today]
        upcoming.sort(key=lambda event: (event["date"], event["start_time"]))

        return copy.deepcopy(upcoming)

    #----- rewards -----

    def get_rewards(self):
        return copy.deepcopy(sorted(self.rewards, key=lambda reward: reward["points_required"]))

    def redeem_reward(self, reward_id):
        user = self._logged_in_user()

        reward = next((reward for reward in self.rewards if reward["id"] == reward_id), None)

        if reward is None:
            raise ApiError("That reward doesn't exist.")

        if user["points"] < reward["points_required"]:
            missing = reward["points_required"] - user["points"]
            raise ApiError(f"You need {missing} more points for that reward.")

        user["points"] -= reward["points_required"]

        redemption = {
            "id": len(self.redemptions) + 1,
            "user_id": user["id"],
            "reward_id": reward["id"],
            "reward_name": reward["name"],
            "points_spent": reward["points_required"],
            "date": date.today().isoformat(),
        }

        self.redemptions.append(redemption)
        return copy.deepcopy(redemption)

    def get_redemptions(self):
        user = self._logged_in_user()

        mine = [redemption for redemption in self.redemptions if redemption["user_id"] == user["id"]]

        return copy.deepcopy(list(reversed(mine)))

    #----- admin -----

    def update_lot(self, lot_id, total=None, pass_type=None):
        self._admin_user()
        lot = self._find_lot(lot_id)

        if total is not None and total < 1:
            raise ApiError("A lot needs at least 1 space.")

        if pass_type is not None and pass_type not in PASS_TYPES:
            raise ApiError(f"Pass type must be one of: {', '.join(PASS_TYPES)}.")

        if total is not None:
            lot["total"] = total
            #open spaces come from live data, but can't be more than the lot holds
            lot["available"] = min(lot["available"], total)

        if pass_type is not None:
            lot["pass_type"] = pass_type

        return self._lot_for_client(lot)

    def add_event(self, name, event_date, start_time, end_time, lot_ids):
        self._admin_user()

        name = name.strip()

        if not name:
            raise ApiError("Please enter an event name.")

        try:
            datetime.strptime(event_date.strip(), "%Y-%m-%d")
        except ValueError:
            raise ApiError("Date must look like 2026-12-05.") from None

        try:
            start = datetime.strptime(start_time.strip(), "%H:%M")
            end = datetime.strptime(end_time.strip(), "%H:%M")
        except ValueError:
            raise ApiError("Times must look like 18:00 (24-hour).") from None

        if end <= start:
            raise ApiError("The event has to end after it starts.")

        if not lot_ids:
            raise ApiError("Please list at least one affected lot.")

        for lot_id in lot_ids:
            self._find_lot(lot_id)

        event = {
            "id": max((event["id"] for event in self.events), default=0) + 1,
            "name": name,
            "date": event_date.strip(),
            "start_time": start.strftime("%H:%M"),
            "end_time": end.strftime("%H:%M"),
            "lot_ids": list(lot_ids),
        }

        self.events.append(event)
        return copy.deepcopy(event)

    def add_reward(self, name, description, points_required):
        self._admin_user()

        name = name.strip()

        if not name:
            raise ApiError("Please enter a reward name.")

        if points_required <= 0:
            raise ApiError("Points must be more than 0.")

        reward = {
            "id": max((reward["id"] for reward in self.rewards), default=0) + 1,
            "name": name,
            "description": description.strip(),
            "points_required": points_required,
        }

        self.rewards.append(reward)
        return copy.deepcopy(reward)

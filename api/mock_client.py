#fake backend for the demo. it keeps everything in memory (it resets when the app restarts)
#but follows the same rules the real backend should, so the screens behave the same either way.
#everything returned is a copy, just like data coming back from a real server.

import copy
from datetime import date, datetime, timedelta

from data.lots import load_lots
from api.base_client import ParkingClient, ApiError
from api.mock_data import USERS, EVENTS, REWARDS


class MockClient(ParkingClient):
    def __init__(self):
        self.lots = load_lots("data_files/lots.txt")

        for number, lot in enumerate(self.lots, start=1):
            lot["id"] = number

        self.users = copy.deepcopy(USERS)
        self.rewards = copy.deepcopy(REWARDS)
        self.redemptions = []
        self.current_user_id = None

        today = date.today()
        self.events = []

        for event in copy.deepcopy(EVENTS):
            event["date"] = (today + timedelta(days=event.pop("days_from_today"))).isoformat()
            self.events.append(event)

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
        return [self._lot_for_client(lot) for lot in self.lots]

    def get_recommended_lots(self, limit=3):
        #MOCK scoring: the emptiest lots (by percent open) are recommended first
        open_lots = [lot for lot in self.lots if lot["available"] > 0]

        ranked = sorted(
            open_lots,
            key=lambda lot: lot["available"] / lot["total"],
            reverse=True
        )

        return [self._lot_for_client(lot) for lot in ranked[:limit]]

    def get_predictions(self, lot_id, hours=3):
        #MOCK prediction: every lot fills up over the next few hours, busier lots fill faster.
        #the real backend will use the prediction model trained on historical data (FR-4)
        lot = self._find_lot(lot_id)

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

    def update_lot_availability(self, lot_id, available):
        self._admin_user()
        lot = self._find_lot(lot_id)

        if not 0 <= available <= lot["total"]:
            raise ApiError(f"Availability must be between 0 and {lot['total']}.")

        lot["available"] = available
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

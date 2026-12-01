"""
The frontend talks to the backend ONLY through the methods in ParkingClient.
No screen or widget reads data files or does business logic itself - they all call `client`
(see api/__init__.py). That way, connecting the real FastAPI backend means writing one new
class with these same methods that sends HTTP requests, without touching any screens.

Each method below lists the REST endpoint it is meant to map to. These are suggestions for the
backend team - if the backend uses different URLs, only the new client class needs to change.

All data is plain dicts/lists, so it maps directly to the JSON the backend sends back.

DATA SHAPES
-----------
user:
    {"id": 1, "username": "demo", "email": "demo@sdsu.edu", "points": 120, "is_admin": False,
     "parking_pass": {"type": "Student", "expiration_date": "2027-05-31"} or None,
     "notification_preferences": {"lot_full": True, "events": True, "rewards": False}}

lot:
    {"id": 1, "name": "East Lot", "available": 640, "total": 1200, "reward_points": 20,
     "pass_type": "Economy Commuter", "x": 2475, "y": 650, "width": 418, "height": 600}
    (pass_type is one of PASS_TYPES below.
     x/y/width/height = where the lot is drawn on the campus map, in map pixels)

prediction:
    {"time": "15:00", "available": 35}

event:
    {"id": 1, "name": "Men's Basketball Game", "date": "2026-12-02",
     "start_time": "18:00", "end_time": "22:00", "lot_ids": [1, 2]}

reward:
    {"id": 1, "name": "Free Coffee", "description": "...", "points_required": 50}

redemption:
    {"id": 1, "reward_id": 1, "reward_name": "Free Coffee", "points_spent": 50, "date": "2026-11-30"}

Dates are "YYYY-MM-DD" and times are 24-hour "HH:MM" strings.

ERRORS
------
When something goes wrong (wrong password, not enough points, server down...), raise
ApiError("message the user should see"). Every screen catches ApiError and shows the message,
so a real client should turn HTTP errors / connection failures into ApiError too.
"""


#the parking pass types a lot can require (and a user's parking pass can be)
from data.constants import PASS_TYPES


class ApiError(Exception):
    pass


class ParkingClient:

    #----- accounts -----

    def login(self, username, password):
        """POST /auth/login  {username, password} -> user.  username can also be an email."""
        raise NotImplementedError

    def signup(self, username, email, password):
        """POST /auth/signup  {username, email, password} -> user (and logs them in)"""
        raise NotImplementedError

    def logout(self):
        """POST /auth/logout"""
        raise NotImplementedError

    def get_current_user(self):
        """GET /users/me -> user.  Raises ApiError if nobody is logged in."""
        raise NotImplementedError

    def update_notification_preferences(self, preferences):
        """PATCH /users/me/notification-preferences  {"events": False, ...} -> user"""
        raise NotImplementedError

    #----- parking -----

    def get_lots(self):
        """GET /lots -> [lot]
        the map calls this every few seconds (polling) to show live availability,
        so it needs to be fast and return up-to-date counts"""
        raise NotImplementedError

    def get_recommended_lots(self, limit=3):
        """GET /lots/recommended?limit=3 -> [lot], best lot first"""
        raise NotImplementedError

    def get_predictions(self, lot_id, hours=3):
        """GET /lots/{lot_id}/predictions?hours=3 -> [prediction], one per upcoming hour"""
        raise NotImplementedError

    def check_in(self, lot_id):
        """POST /lots/{lot_id}/check-in -> {"points_earned": 20, "user": user}"""
        raise NotImplementedError

    #----- events -----

    def get_events(self):
        """GET /events -> [event], upcoming only, soonest first"""
        raise NotImplementedError

    #----- rewards -----

    def get_rewards(self):
        """GET /rewards -> [reward], cheapest first"""
        raise NotImplementedError

    def redeem_reward(self, reward_id):
        """POST /rewards/{reward_id}/redeem -> redemption"""
        raise NotImplementedError

    def get_redemptions(self):
        """GET /users/me/redemptions -> [redemption], newest first"""
        raise NotImplementedError

    #----- admin (only for users with is_admin) -----

    def update_lot(self, lot_id, total=None, pass_type=None):
        """PATCH /admin/lots/{lot_id}  {total, pass_type} (either one can be left out) -> lot.
        changes how many spaces the lot has and/or which pass it requires.
        `available` is not set by admins - it comes from live parking data"""
        raise NotImplementedError

    def add_event(self, name, event_date, start_time, end_time, lot_ids):
        """POST /admin/events  {name, date, start_time, end_time, lot_ids} -> event"""
        raise NotImplementedError

    def add_reward(self, name, description, points_required):
        """POST /admin/rewards  {name, description, points_required} -> reward"""
        raise NotImplementedError

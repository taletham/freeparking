"""
How the app talks to the FreeParKing backend: REST requests over HTTP(S) (design doc 4.1).
No screen or widget reads data files or does business logic itself - they all call `client`
(see mobile/api/__init__.py), and every rule lives in the backend.

Uses only Python's standard library, so the app needs no extra packages for networking.

DATA SHAPES (plain dicts/lists, exactly the JSON the backend sends)
-----------
user:
    {"id": 1, "username": "demo", "email": "demo@jacks.sdstate.edu", "points": 120, "is_admin": False,
     "mfa_enabled": False,
     "parking_pass": {"type": "Commuter", "expiration_date": "2027-05-31"} or None,
     "notification_preferences": {"lot_full": True, "events": True, "rewards": False}}

lot:
    {"id": 1, "name": "East Lot", "available": 640, "total": 1200, "reward_points": 20,
     "pass_type": "Economy Commuter", "x": 2475, "y": 650, "width": 418, "height": 600,
     "last_updated": "2026-12-05T14:30:00", "data_stale": False}
    (x/y/width/height = where the lot is drawn on the campus map, in map pixels.
     data_stale = the lot's sensor hasn't reported for a while.
     recommended lots also have "score", "matches_pass" and, with a destination, "walk_minutes")

prediction:   {"time": "15:00", "available": 35}
building:     {"id": 12, "name": "Frost Arena"}
event:        {"id": 1, "name": "Basketball Game", "location": "Frost Arena", "date": "2026-12-02",
               "start_time": "18:00", "end_time": "22:00", "lot_ids": [1, 2]}
reward:       {"id": 1, "name": "Free Coffee", "description": "...", "points_required": 50}
redemption:   {"id": 1, "reward_id": 1, "reward_name": "Free Coffee", "points_spent": 50, "date": "2026-11-30"}
notification: {"id": 1, "type": "events", "message": "...", "lot_id": None,
               "sent_time": "2026-12-05T14:30:00", "read": False}

Dates are "YYYY-MM-DD" and times are 24-hour "HH:MM" strings.

ERRORS
------
Anything that goes wrong (wrong password, not enough points, server down...) raises
ApiError("message the user should see"). Every screen catches ApiError and shows the message.
"""

import gzip
import json
import os
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


class ApiError(Exception):
    pass


class MfaRequired(ApiError):
    #login() raises this when the account has two-step login on: ask for the 6-digit code,
    #then call complete_mfa_login(code)
    pass


class ParkingClient:
    def __init__(self, base_url, timeout=10):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout #seconds before giving up (long enough for a slow 3G connection)
        self.token = None #login token, sent with every request after logging in
        self.mfa_token = None #between the password and the 6-digit code
        self.traffic_mode = "normal" #demo traffic simulation mode (shown on the map)
        self.demo = None #is the server in demo mode? (asked once, see is_demo)

        #HTTPS with a self-signed certificate: point FREEPARKING_CA_CERT at it (NFR-3.2.4)
        ca_file = os.environ.get("FREEPARKING_CA_CERT", "").strip()
        self.ssl_context = ssl.create_default_context(cafile=ca_file) if ca_file else None

    #----- HTTP -----

    def _request(self, method, path, body=None, params=None):
        url = self.base_url + path

        if params:
            url += "?" + urlencode({key: value for key, value in params.items() if value is not None})

        headers = {"Accept": "application/json", "Accept-Encoding": "gzip"} #smaller responses on slow networks
        data = None

        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = Request(url, data=data, headers=headers, method=method)

        try:
            with urlopen(request, timeout=self.timeout, context=self.ssl_context) as response:
                raw = response.read()

                if response.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
        except HTTPError as error: #the server answered with an error (400, 401, 404...)
            raise ApiError(self._error_message(error)) from None
        except (URLError, TimeoutError, OSError): #couldn't reach the server at all
            raise ApiError("Can't reach the FreeParKing server.") from None

        text = raw.decode("utf-8")
        return json.loads(text) if text else None

    @staticmethod
    def _error_message(error):
        try:
            raw = error.read()

            if error.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)

            detail = json.loads(raw.decode("utf-8")).get("detail")
        except (ValueError, AttributeError, OSError):
            detail = None

        if isinstance(detail, str):
            return detail

        return f"Something went wrong (error {error.code})."

    def is_demo(self):
        #True if the server runs in demo mode (simulated traffic, demo accounts)
        if self.demo is None:
            try:
                self.demo = bool(self._request("GET", "/")["demo"])
            except (ApiError, KeyError, TypeError):
                return False

        return self.demo

    #----- accounts -----

    def login(self, username, password):
        """POST /auth/login -> user. Raises MfaRequired if a 6-digit code is needed next."""
        result = self._request("POST", "/auth/login", {"username": username, "password": password})

        if result.get("mfa_required"):
            self.mfa_token = result["mfa_token"]
            raise MfaRequired("Enter the 6-digit code from your authenticator app.")

        self.token = result["token"]
        return result["user"]

    def complete_mfa_login(self, code):
        """POST /auth/login/mfa -> user"""
        result = self._request("POST", "/auth/login/mfa", {"mfa_token": self.mfa_token or "", "code": code})
        self.mfa_token = None
        self.token = result["token"]
        return result["user"]

    def cancel_mfa_login(self):
        self.mfa_token = None

    def signup(self, username, email, password):
        """POST /auth/signup -> user (and logs them in)"""
        result = self._request("POST", "/auth/signup", {"username": username, "email": email, "password": password})
        self.token = result["token"]
        return result["user"]

    def logout(self):
        try:
            self._request("POST", "/auth/logout")
        except ApiError:
            pass #logging out locally still works if the server can't be reached
        finally:
            self.token = None

    def get_current_user(self):
        """GET /users/me -> user"""
        if not self.token:
            raise ApiError("Please log in first.")

        return self._request("GET", "/users/me")

    def update_notification_preferences(self, preferences):
        """PATCH /users/me/notification-preferences  {"events": False, ...} -> user"""
        return self._request("PATCH", "/users/me/notification-preferences", preferences)

    def set_parking_pass(self, pass_type, expiration_date):
        """PUT /users/me/parking-pass -> user. pass_type None removes the pass"""
        return self._request("PUT", "/users/me/parking-pass", {"type": pass_type, "expiration_date": expiration_date})

    def start_mfa_setup(self):
        """POST /users/me/mfa/setup -> {"secret", "uri"}"""
        return self._request("POST", "/users/me/mfa/setup")

    def enable_mfa(self, code):
        return self._request("POST", "/users/me/mfa/enable", {"code": code})

    def disable_mfa(self, code):
        return self._request("POST", "/users/me/mfa/disable", {"code": code})

    #----- notifications -----

    def get_notifications(self):
        """GET /users/me/notifications -> {"unread": 2, "notifications": [notification]}"""
        return self._request("GET", "/users/me/notifications")

    def mark_notifications_read(self):
        return self._request("POST", "/users/me/notifications/read")

    #----- parking -----

    def get_lots(self):
        """GET /lots -> [lot]. the map polls this every few seconds for live availability"""
        return self._request("GET", "/lots")

    def get_recommended_lots(self, limit=3, destination=None):
        """GET /lots/recommended?limit=3&destination=Frost Arena -> [lot], best first"""
        return self._request("GET", "/lots/recommended", params={"limit": limit, "destination": destination})

    def get_predictions(self, lot_id, hours=3):
        """GET /lots/{lot_id}/predictions?hours=3 -> [prediction], one per upcoming hour"""
        return self._request("GET", f"/lots/{lot_id}/predictions", params={"hours": hours})

    def check_in(self, lot_id):
        """POST /lots/{lot_id}/check-in -> {"points_earned": 20, "user": user}"""
        return self._request("POST", f"/lots/{lot_id}/check-in")

    def get_buildings(self):
        """GET /buildings -> [building]"""
        return self._request("GET", "/buildings")

    #----- events and rewards -----

    def get_events(self):
        """GET /events -> [event], upcoming only, soonest first"""
        return self._request("GET", "/events")

    def get_rewards(self):
        """GET /rewards -> [reward], cheapest first"""
        return self._request("GET", "/rewards")

    def redeem_reward(self, reward_id):
        """POST /rewards/{reward_id}/redeem -> redemption"""
        return self._request("POST", f"/rewards/{reward_id}/redeem")

    def get_redemptions(self):
        """GET /users/me/redemptions -> [redemption], newest first"""
        return self._request("GET", "/users/me/redemptions")

    #----- admin (only for users with is_admin) -----

    def update_lot(self, lot_id, total=None, pass_type=None):
        """PATCH /admin/lots/{lot_id} -> lot. open spaces come from the sensors, not admins"""
        body = {key: value for key, value in {"total": total, "pass_type": pass_type}.items() if value is not None}
        return self._request("PATCH", f"/admin/lots/{lot_id}", body)

    def add_event(self, name, location, event_date, start_time, end_time, lot_ids):
        return self._request("POST", "/admin/events", _event_body(name, location, event_date, start_time, end_time, lot_ids))

    def update_event(self, event_id, name, location, event_date, start_time, end_time, lot_ids):
        return self._request("PUT", f"/admin/events/{event_id}",
                             _event_body(name, location, event_date, start_time, end_time, lot_ids))

    def delete_event(self, event_id):
        return self._request("DELETE", f"/admin/events/{event_id}")

    def add_reward(self, name, description, points_required):
        return self._request("POST", "/admin/rewards", _reward_body(name, description, points_required))

    def update_reward(self, reward_id, name, description, points_required):
        return self._request("PUT", f"/admin/rewards/{reward_id}", _reward_body(name, description, points_required))

    def delete_reward(self, reward_id):
        return self._request("DELETE", f"/admin/rewards/{reward_id}")

    def get_model_status(self):
        """GET /admin/model -> {"training", "last_error", "history": {...}, "metrics": {...} or None}"""
        return self._request("GET", "/admin/model")

    def retrain_model(self):
        return self._request("POST", "/admin/model/retrain")

    #----- demo mode only (Ctrl+R) -----

    def next_traffic_mode(self):
        self.traffic_mode = self._request("POST", "/demo/traffic-mode/next")["mode"]
        return self.traffic_mode


def _event_body(name, location, event_date, start_time, end_time, lot_ids):
    return {"name": name, "location": location, "date": event_date,
            "start_time": start_time, "end_time": end_time, "lot_ids": lot_ids}


def _reward_body(name, description, points_required):
    return {"name": name, "description": description, "points_required": points_required}

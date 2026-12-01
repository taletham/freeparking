#talks to the real FastAPI backend (backend/) over HTTP.
#uses only Python's standard library, so the mobile app needs no extra packages.
#HTTP errors and connection problems become ApiError("message"), which every screen shows

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from api.base_client import ApiError, ParkingClient


class RestClient(ParkingClient):
    def __init__(self, base_url, timeout=5):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout #seconds before giving up on the server
        self.token = None #login token, sent with every request after logging in
        self.traffic_mode = "normal" #demo traffic simulation mode (shown on the map)

    #----- HTTP -----

    def _request(self, method, path, body=None, params=None):
        url = self.base_url + path

        if params:
            url += "?" + urlencode(params)

        headers = {"Accept": "application/json"}
        data = None

        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = Request(url, data=data, headers=headers, method=method)

        try:
            with urlopen(request, timeout=self.timeout) as response:
                text = response.read().decode("utf-8")
        except HTTPError as error: #the server answered with an error (400, 401, 404...)
            raise ApiError(self._error_message(error)) from None
        except (URLError, TimeoutError, OSError): #couldn't reach the server at all
            raise ApiError("Can't reach the FreeParKing server.") from None

        return json.loads(text) if text else None

    @staticmethod
    def _error_message(error):
        try:
            detail = json.loads(error.read().decode("utf-8")).get("detail")
        except (ValueError, AttributeError):
            detail = None

        if isinstance(detail, str):
            return detail

        return f"Something went wrong (error {error.code})."

    #----- accounts -----

    def login(self, username, password):
        result = self._request("POST", "/auth/login", {"username": username, "password": password})
        self.token = result["token"]
        return result["user"]

    def signup(self, username, email, password):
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
        if not self.token:
            raise ApiError("Please log in first.")

        return self._request("GET", "/users/me")

    def update_notification_preferences(self, preferences):
        return self._request("PATCH", "/users/me/notification-preferences", preferences)

    #----- parking -----

    def get_lots(self):
        return self._request("GET", "/lots")

    def get_recommended_lots(self, limit=3):
        return self._request("GET", "/lots/recommended", params={"limit": limit})

    def get_predictions(self, lot_id, hours=3):
        return self._request("GET", f"/lots/{lot_id}/predictions", params={"hours": hours})

    def check_in(self, lot_id):
        return self._request("POST", f"/lots/{lot_id}/check-in")

    #----- events -----

    def get_events(self):
        return self._request("GET", "/events")

    #----- rewards -----

    def get_rewards(self):
        return self._request("GET", "/rewards")

    def redeem_reward(self, reward_id):
        return self._request("POST", f"/rewards/{reward_id}/redeem")

    def get_redemptions(self):
        return self._request("GET", "/users/me/redemptions")

    #----- admin -----

    def update_lot(self, lot_id, total=None, pass_type=None):
        body = {key: value for key, value in {"total": total, "pass_type": pass_type}.items() if value is not None}
        return self._request("PATCH", f"/admin/lots/{lot_id}", body)

    def add_event(self, name, event_date, start_time, end_time, lot_ids):
        return self._request("POST", "/admin/events", {
            "name": name, "date": event_date, "start_time": start_time,
            "end_time": end_time, "lot_ids": lot_ids,
        })

    def add_reward(self, name, description, points_required):
        return self._request("POST", "/admin/rewards", {
            "name": name, "description": description, "points_required": points_required,
        })

    #----- demo (Ctrl+R) -----

    def next_traffic_mode(self):
        self.traffic_mode = self._request("POST", "/demo/traffic-mode/next")["mode"]
        return self.traffic_mode

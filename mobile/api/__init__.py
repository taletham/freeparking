#the ONE place that decides which backend server the app talks to.
#
#  - set FREEPARKING_API_URL to use a backend that's already running, e.g.
#        PowerShell:  $env:FREEPARKING_API_URL = "http://127.0.0.1:8000"
#  - leave it unset and the app starts the backend itself, in the background on this computer
#    (handy for trying it out: one command runs the whole system)
#
#either way, the app only ever talks to the backend through REST requests (client.py).

import os

from data.constants import PASS_TYPES
from mobile.api.client import ApiError, MfaRequired, ParkingClient

API_URL = os.environ.get("FREEPARKING_API_URL", "").strip()

if API_URL:
    client = ParkingClient(API_URL)
else:
    from mobile.api.local_server import start_local_backend
    client = ParkingClient(start_local_backend())

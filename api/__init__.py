#the ONE place that decides which backend the app talks to.
#
#  - set the environment variable FREEPARKING_API_URL to use the real FastAPI backend, e.g.
#        PowerShell:  $env:FREEPARKING_API_URL = "http://127.0.0.1:8000"
#  - leave it unset to use MockClient, a fake in-memory backend (works with no server running)
#
#both have the same methods (see base_client.py), so no screen needs to know which one it got.

import os

from api.base_client import ApiError, ParkingClient, PASS_TYPES
from api.mock_client import MockClient
from api.rest_client import RestClient

API_URL = os.environ.get("FREEPARKING_API_URL", "").strip()

if API_URL:
    client = RestClient(API_URL)
else:
    client = MockClient()

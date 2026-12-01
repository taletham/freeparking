#the ONE place that decides which backend the app talks to.
#
#right now it's MockClient, a fake in-memory backend for the demo.
#when the FastAPI backend is ready, write a class with the same methods as ParkingClient
#(see base_client.py - it lists every method, endpoint, and data shape) that sends HTTP
#requests, and swap it in here. for example:
#
#   from api.rest_client import RestClient
#   client = RestClient("https://your-backend-url")
#
#nothing else in the app needs to change.

from api.base_client import ApiError, ParkingClient
from api.mock_client import MockClient

client = MockClient()


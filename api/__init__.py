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

# replacement code --- 
#Previously, the application always used MockClient, which stored demo data in memory. This meant that changes could be lost when the application restarted.
#this version is to support switching between MockClient and PostgresClient.
import os

from api.base_client import ApiError, ParkingClient
from api.mock_client import MockClient

# Read the PostgreSQL connection URL from the environment.
# This keeps database credentials outside the source code.
database_url = os.getenv("DATABASE_URL")

if database_url:
    # Use PostgreSQL when a database connection is configured.
    # PostgresClient handles persistent parking lot data.
    from api.postgres_client import PostgresClient
    client = PostgresClient(database_url)
else:
    # Keep using MockClient when PostgreSQL is not configured.
    # This allows developers to run the application without
    # installing or connecting to PostgreSQL.
    client = MockClient()

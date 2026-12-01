# FreeParKing backend

FastAPI + SQLite backend for the FreeParKing app, following the design document's
layered architecture.

| Folder | Layer | Job |
|---|---|---|
| `backend/routes/` | Controllers | Receive HTTP requests, call a service, return JSON |
| `backend/services/` | Services | All the rules: validation, rewards, check-ins, predictions, admin tools |
| `backend/repositories/` | Repositories | The only code that runs SQL |
| `database/` | Database | SQLite tables and starting data |
| `prediction/` | Prediction | Random forest model for capacity predictions (FR-4) |

## Running it

All commands are run from the project folder, using the project's virtual environment.

```
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

- Interactive docs for every endpoint, with a "Try it out" button: http://127.0.0.1:8000/docs
- The database (`database/freeparking.db`) is created and filled with demo data on first start.
- To wipe it and start fresh: `python -m database.database --reset`
- To retrain the prediction model: `python -m prediction.model`

## Running the app against the backend

Start the backend first, then in a second terminal (PowerShell):

```
$env:FREEPARKING_API_URL = "http://127.0.0.1:8000"
python main.py
```

Without `FREEPARKING_API_URL`, the app uses its built-in fake backend (`api/mock_client.py`),
so it still works with no server running.

## Demo accounts

| Username | Password | Role |
|---|---|---|
| demo | password123 | Student, 120 reward points |
| admin | admin123 | Administrator |

## API

The contract (every endpoint, request, and response shape) is documented in
`api/base_client.py`. Summary:

| Method | Endpoint | Login |
|---|---|---|
| POST | `/auth/login`, `/auth/signup` → `{user, token}` | - |
| POST | `/auth/logout` | token |
| GET | `/users/me` | token |
| PATCH | `/users/me/notification-preferences` | token |
| GET | `/users/me/redemptions` | token |
| GET | `/lots`, `/lots/recommended?limit=`, `/lots/{id}/predictions?hours=` | - |
| POST | `/lots/{id}/check-in` | token |
| GET | `/events`, `/rewards` | - |
| POST | `/rewards/{id}/redeem` | token |
| PATCH | `/admin/lots/{id}` `{total, pass_type}` | admin |
| POST | `/admin/events`, `/admin/rewards` | admin |
| GET/POST | `/demo/traffic-mode`, `/demo/traffic-mode/next` | - (demo only) |

- Send the token as `Authorization: Bearer <token>`.
- Errors come back as `{"detail": "message for the user"}` with status 400, 401, 403, 404, 422, or 503.
- Passwords are stored as salted PBKDF2-SHA256 hashes (NFR-3.1.4).

## Demo-only parts

- **Live lot counts are simulated** (`services/traffic_simulator.py`): cars move in and out every
  2 seconds, and `/demo/traffic-mode/next` (Ctrl+R in the app) switches between normal, rush hour,
  and leaving. A real deployment would get counts from lot sensors and remove `demo_routes.py`.
- **The prediction model is trained on simulated history** (`prediction/data_processing.py`).
  With real data, replace `generate_history()` with a database query.
- **Not built yet** from the design document: HTTPS (use a reverse proxy in deployment),
  multi-factor authentication, hourly backups, push notifications.

## Tests

```
python -m unittest tests.test_backend -v
```

# FreeParKing backend

The FastAPI and SQLite backend, using the design document's layered architecture (section 4.1).
For installing and running the whole system, see the [main README](../README.md).

| Folder | Layer | Job |
|---|---|---|
| `backend/routes/` | Controllers | Receive HTTP requests, call a service, return JSON |
| `backend/services/` | Services | All the rules: validation, login security, live counts, rewards, notifications, recommendations, admin tools, scheduled jobs |
| `backend/repositories/` | Repositories | The only code that runs SQL |
| `database/` | Database | SQLite tables, starting data, backups |
| `prediction/` | Prediction | Random forest model for capacity predictions (FR-4) |

```
uvicorn backend.main:app --reload       # then open http://127.0.0.1:8000/docs
```

## Where data comes from

```
lot sensors ──POST /sensors/readings──▶ availability_service ──▶ lots.available  ──▶ GET /lots (app map)
(demo: traffic_simulator)                      │
                                               ├──▶ availability_history ──▶ prediction model (training)
                                               └──▶ notification_service ──▶ "lot almost full" alerts
```

- `services/availability_service.py` is the only place a lot's count changes.
- `services/traffic_simulator.py` runs only in demo mode (`FREEPARKING_DEMO=1`). Its counts are not saved to the history.
- `services/scheduler.py` runs on a background thread. Every hour it backs up the database; every 24 hours it retrains the model, once there is real history; and it removes expired sessions.

## API

Send the login token as `Authorization: Bearer <token>`.

Errors come back as `{"detail": "message for the user"}`. The status code is one of:
- 400: bad input
- 401: not logged in
- 403: not allowed
- 404: not found
- 422: wrong types
- 429: too many tries
- 503: unavailable

| Method | Endpoint | Who |
|---|---|---|
| POST | `/auth/login` → `{user, token}`, or `{mfa_required, mfa_token}` if the account uses MFA | anyone |
| POST | `/auth/login/mfa` `{mfa_token, code}` → `{user, token}` | anyone |
| POST | `/auth/signup` → `{user, token}`; `/auth/logout` | anyone |
| GET | `/users/me` | user |
| PATCH | `/users/me/notification-preferences` `{lot_full, events, rewards}` | user |
| PUT | `/users/me/parking-pass` `{type, expiration_date}` | user |
| GET | `/users/me/redemptions` | user |
| GET / POST | `/users/me/notifications`, `/users/me/notifications/read` | user |
| POST | `/users/me/mfa/setup` → `{secret, uri}`; `/users/me/mfa/enable` and `/users/me/mfa/disable`, each with `{code}` | user |
| GET | `/lots`, `/lots/recommended?limit=&destination=`, `/lots/{id}/predictions?hours=1-3`, `/buildings` | anyone |
| POST | `/lots/{id}/check-in` | user |
| GET | `/events`, `/rewards` | anyone |
| POST | `/rewards/{id}/redeem` | user |
| POST | `/sensors/readings` | sensors (`X-Sensor-Key` header) |
| PATCH | `/admin/lots/{id}` `{total, pass_type}` | admin |
| POST / PUT / DELETE | `/admin/events`, `/admin/events/{id}` | admin |
| POST / PUT / DELETE | `/admin/rewards`, `/admin/rewards/{id}` | admin |
| GET / POST | `/admin/model`, `/admin/model/retrain` | admin |
| GET / POST | `/demo/traffic-mode`, `/demo/traffic-mode/next` | demo mode only |

The JSON shapes the app uses are listed at the top of `mobile/api/client.py`.

## Security

- **Passwords** are stored as salted PBKDF2-SHA256 hashes, with 200,000 iterations. A password needs at least 8 characters, including a letter and a number.
- **Lockout:** 5 wrong passwords or codes in a row lock the account for 15 minutes.
- **Two-step login** uses standard TOTP codes (RFC 6238), so any authenticator app works.
- **Sessions** expire after 7 days, or 12 hours for administrators.
- **Sensor requests** must carry the shared secret `FREEPARKING_SENSOR_KEY`, which is compared in constant time.

## Connecting the lot sensors

Start the backend in live mode with a sensor key. In PowerShell:
1. Run: `$env:FREEPARKING_DEMO = "0"`
2. Run: `$env:FREEPARKING_SENSOR_KEY = "a-long-random-secret"` (use your own secret)
3. Run: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`

Each sensor or gate counter then sends readings like this:

```http
POST /sensors/readings
X-Sensor-Key: a-long-random-secret
Content-Type: application/json

{"readings": [
  {"lot_id": 1, "available": 512},
  {"lot_id": 2, "entered": 3, "exited": 1, "time": "2026-12-05T14:30:00"}
]}
```

- `available`: open spaces, from occupancy sensors or cameras.
- `entered` / `exited`: cars in and out since the last report, from gate counters.
- `time` is optional; it defaults to now.

Lot ids are shown on the Admin page, in the order of `data_files/lots.txt`.

## Importing historical data

1. Run: `python -m prediction.import_history past_records.csv`
2. Run: `python -m prediction.model`

The CSV needs the columns `timestamp`, `lot_id` or `lot_name`, `available` or `occupied`, and optionally `total`. `prediction/data/parking_history.csv` is an example. Once there are 14 or more days of history, the model trains on it instead of simulated data.

## All settings

| Variable | Default | Purpose |
|---|---|---|
| `FREEPARKING_API_URL` | not set | **App:** URL of the backend. If it isn't set, the app starts the backend itself. |
| `FREEPARKING_CA_CERT` | not set | **App:** certificate file to trust, if the backend uses a self-signed HTTPS certificate |
| `FREEPARKING_DEMO` | `1` | `1` = demo mode, `0` = live mode |
| `FREEPARKING_SENSOR_KEY` | not set | Secret key sensors must send. If it isn't set, the sensor endpoint is off. |
| `FREEPARKING_DB` | `database/freeparking.db` | SQLite database file |
| `FREEPARKING_BACKUP_DIR` | `database/backups` | Where backups go |
| `FREEPARKING_BACKUP_INTERVAL_HOURS` | `1` | How often to back up (`0` = never) |
| `FREEPARKING_BACKUP_KEEP` | `48` | How many backups to keep |
| `FREEPARKING_RETRAIN_INTERVAL_HOURS` | `24` | How often to retrain the model once there's real history (`0` = only by hand) |
| `FREEPARKING_PUSH_WEBHOOK` | not set | URL of a third-party push service; every notification is also POSTed there as JSON |
| `FREEPARKING_SENSOR_STALE_MINUTES` | `15` | How long without a report before a lot is marked out of date |
| `FREEPARKING_HISTORY_INTERVAL_MINUTES` | `5` | How often a lot's count is saved to the history |
| `FREEPARKING_SESSION_DAYS` / `FREEPARKING_ADMIN_SESSION_HOURS` | `7` / `12` | How long a login lasts |

## HTTPS

Uvicorn can serve HTTPS directly. With a certificate (`cert.pem`) and its key (`key.pem`):

Run: `uvicorn backend.main:app --host 0.0.0.0 --port 443 --ssl-keyfile key.pem --ssl-certfile cert.pem`

Or put the backend behind a reverse proxy such as nginx or Caddy. Either way, point the app's `FREEPARKING_API_URL` at the `https://` address.

## Backups

- Make one now: `python -m database.backup`
- Restore one: stop the backend, then copy the backup file over `database/freeparking.db`

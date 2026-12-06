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

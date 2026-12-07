# FreeParKing

**FreePar King Technologies Parking Tracker** — by Zeke Engelmann, Shirin Chang, Tessa Letham, and Caden Prince

## 1. Requirements

- Python - v3.14
- pip - comes with Python

No database server is needed. SQLite is built into Python, and the database file is created automatically.

---

## 2. Installation

1. **Get the code**
   - Unzip the ZIP file and open a terminal inside the `freeparking` folder.
2. **Create the virtual environment**
   - Run: `python -m venv venv`
   - This makes a new folder called `venv` inside `freeparking`.
3. **Activate the virtual environment** (do this every time you open a new terminal for this project)
   - If using PowerShell: run `.\venv\Scripts\Activate.ps1`
   - If using Windows Command Prompt: run `venv\Scripts\activate.bat`
   - When it works, the terminal prompt starts with `(venv)`.
4. **Install the dependencies**
5. - move into the directory of the freeparking folder. Example: 'cd C:\Users\USERNAME\Downloads\freeparking'
   - With the virtual environment active, run: `pip install -r requirements.txt`

---

## 3. Running the application

Before running, make sure:
- the terminal is inside the `freeparking` folder
- the prompt starts with `(venv)`

Run: `python -m mobile.main`

This opens the app window and starts the backend. On the first launch, the backend creates the database and fills it with demo data. To quit, close the app window.

---

## 4. Using the app

### Accounts

There are two demo accounts:
1. username: `demo`, password: `password123`, role: Student
2. username: `admin`, password: `admin123`, role: Admin

You can also create your own account on the sign up screen.

### Screens

**Map:**
- Live lot availability, refreshed every 3 seconds
- Lots are colored green (open), orange (filling up) or red (almost full)
- Pick a building under **Going to** and the app recommends the best lot, weighing open space, walking distance and your parking pass
- **Other options** shows the next-best lots
- Click any lot to see:
  - its current count, and how long ago its sensor reported
  - predictions for the next 3 hours
  - upcoming events that affect it
  - an **I parked here** button that earns reward points (emptier lots give more). It can only be used once every 2 hours, to prevent reward farming.

**Events:**
- Upcoming events that affect parking, with their location and the affected lots

**Rewards:**
- Your points, rewards you can redeem, and your redemption history

**Alerts:**
- Your notifications. A pop-up also appears when a new one arrives.
- Which alerts you get can be changed on the Account page.

**Account:**
- Your parking pass
- Which alerts you want
- Two-step login (works with authenticator apps like Google Authenticator or Authy)

**Admin Tools** (for administrators):
- Change each lot's size and required pass
- Add, edit or delete events and rewards
- See how accurate the prediction model is, and retrain it

---

## 5. Configuration

The app works with no configuration. Settings are optional environment variables, set in the terminal **before** starting the app. In PowerShell, for example, run `$env:FREEPARKING_DEMO = "0"`, then run `python -m mobile.main`.

### Demo mode vs. live mode

To run for real, the system only needs two kinds of real data: live counts from lot sensors and historical parking records for the prediction model.

- **Demo mode (default):** lot counts are simulated, and the database starts with demo accounts, events and rewards.
- **Live mode** (`FREEPARKING_DEMO=0`): lot counts come only from the lots' sensors, and the database starts with just the lots and buildings. Create the first admin with: `python -m database.create_admin <username> <email>`

### Main settings

| Setting | Default | What it does |
|---|---|---|
| `FREEPARKING_DEMO` | `1` | `1` = demo mode, `0` = live mode |
| `FREEPARKING_SENSOR_KEY` | not set | Secret key the lot sensors must send to `POST /sensors/readings`. If it isn't set, sensor input is off. |
| `FREEPARKING_API_URL` | not set | Use a backend already running elsewhere (e.g. `http://127.0.0.1:8000`) instead of starting one inside the app |
| `FREEPARKING_DB` | `database/freeparking.db` | Where the database file is stored |
| `FREEPARKING_BACKUP_INTERVAL_HOURS` | `1` | How often the database is backed up (into `database/backups`) |

### Useful commands

- Reset the database to fresh demo data: `python -m database.database --reset`
- Import historical parking records from a CSV: `python -m prediction.import_history <file.csv>`
- Retrain the prediction model: `python -m prediction.model`
- Run the tests: `python -m unittest discover tests -v`

More detail on these (sensor request format, every setting, HTTPS) is in [backend/README.md](backend/README.md).

---

## 6. Project structure
The structure follows the design document's development view (section 4.2.3):

```
freeparking/
├── mobile/                # Kivy app (client)
│   ├── main.py            #   Entry point: python -m mobile.main
│   ├── screens/           #   Login, signup, map, events, rewards, alerts, account, admin
│   ├── widgets/           #   Header, map canvas, lot popup, shared UI pieces
│   └── api/               #   REST client (the app's only way to reach the backend)
├── backend/               # FastAPI backend
│   ├── main.py            #   Creates the app: uvicorn backend.main:app
│   ├── config.py          #   Every setting (environment variables)
│   ├── routes/            #   Controllers: HTTP endpoints
│   ├── services/          #   Business rules: auth, lots, sensors, notifications, admin, scheduler...
│   └── repositories/      #   The only code that runs SQL
├── prediction/            # Random forest model
│   ├── model.py           #   Training, evaluation and predictions
│   ├── data_processing.py #   History (database or simulated) to model features
│   └── import_history.py  #   Imports past parking records
├── database/              # SQLite schema, starting data, backups, create_admin
├── data/, data_files/     # Campus data shared by app and backend (lots, buildings, roads)
├── tests/                 # Automated tests
└── requirements.txt
```

More detail on the backend (every endpoint, and how the layers fit together) is in [backend/README.md](backend/README.md).

---

## 7. How the implementation meets the design document

| Design document item | Where it's implemented |
|---|---|
| FR-2: fetch and display map info with current availability and updates | `POST /sensors/readings` → `availability_service`; the map polls `GET /lots` every 3 s |
| FR-4: predict capacity for the next few hours from past data | `prediction/` random forest, trained on `availability_history`; `GET /lots/{id}/predictions` |
| FR-5: administrators maintain parking information | Admin Tools: lots, events, rewards and the model (`/admin/...`, admin-only) |
| NFR-3.1.1: 60 fps, account info in under 2 s | Map drawn straight onto the canvas (text as textures, not widgets); live updates fetched on a background thread |
| NFR-3.1.2: works on throttled Fast 3G | Small JSON responses, gzip compression, 10 s timeouts |
| NFR-3.1.4: hourly backups, hashed passwords, encrypted communication | `scheduler` + `database/backup.py`; salted PBKDF2-SHA256; HTTPS (see backend/README.md) |
| NFR-3.2.8: error message if the map fails to load | Map shows **OFFLINE** with a retry button; lots with silent sensors are flagged |
| NFR-3.3.1 / 3.3.3: prediction in under 5 s, at least 75% accurate | The model loads once at startup. It is 77% accurate on held-out data, and the Admin page shows accuracy after each retraining. |
| Security: MFA, password rules, strict admin access | Two-step login (TOTP), passwords need 8+ characters with a letter and a number, a 15-minute lockout after 5 failed tries, 12-hour admin sessions |
| Rewards move traffic to emptier lots (problem 1.2.4) | Check-in points depend on how empty the lot is; one check-in every 2 hours |
| Notifications (class diagram, DFD process 5.0) | In-app inbox + pop-ups, per-user preferences, optional third-party push (`FREEPARKING_PUSH_WEBHOOK`) |
| Recommendations by destination (Meeting 4) | `GET /lots/recommended?destination=`: score = open space + closeness, user's pass first |
| ADR 5.1–5.3: client-server, SQLite, synchronous | As described in the design document |

### Notes and limitations

- **Map:** ADR 5.4 planned a third-party map API. The app instead draws its own campus map from `data_files/`. This keeps it free and fully offline (budget constraint 3.1.1), and lot positions come from the backend.
- **Push notifications** reach phones only once `FREEPARKING_PUSH_WEBHOOK` points to a push provider such as Firebase Cloud Messaging. Until then, alerts appear in the app.
- **Simulated data:** until real sensors and records are connected, live counts and the model's training history are simulated, as described in section 5.
- **Approximate values:** walking times use an approximate map scale (about 0.5 m per map pixel), and lot capacities and pass types in `data_files/lots.txt` are sample values.

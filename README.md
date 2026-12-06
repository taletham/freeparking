# FreeParKing

**FreePar King Technologies Parking Tracker** — by Zeke Engelmann, Shirin Chang, Tessa Letham, and Caden Prince

FreeParKing is an interactive campus parking system. It has three parts:

- **A Kivy app** with a live campus map. Lots are colored by how full they are, and the app recommends a lot based on where you're going.
- **Capacity predictions** for the next three hours, from a scikit-learn random forest.
- **Incentives:** reward points for parking in emptier lots, event alerts, and notifications.

The architecture follows the design document. The Kivy app talks to a FastAPI backend over REST. The backend is layered into controllers, services and repositories, uses a SQLite database, and has a prediction module.

| Part | Technology |
|---|---|
| App (client) | Python + Kivy |
| Backend / API | Python + FastAPI (served by Uvicorn) |
| Database | SQLite |
| Prediction | pandas + scikit-learn (random forest) |

---

## 1. Requirements

| Requirement | Version |
|---|---|
| Python | **3.14** (tested with 3.14.7) |
| pip | comes with Python |
| OS | Windows 10/11 (tested). macOS and Linux should also work. |

No database server is needed. SQLite is built into Python, and the database file is created automatically.

---

## 2. Installation

Each step below gives the exact command to type into a terminal, then press **Enter**. On Windows, use **PowerShell**.

### 2.1 Get the code

**If you have the ZIP file:** unzip it, then open a terminal inside the `freeparking` folder. That's the folder containing `README.md`, `mobile` and `backend`.

> **Tip (Windows):** open the `freeparking` folder in File Explorer, click the address bar, type `powershell`, and press Enter. A PowerShell window opens already inside the folder.

**If you're using GitHub instead:**

1. Run: `git clone https://github.com/taletham/freeparking.git`
2. Run: `cd freeparking`

### 2.2 Create a virtual environment

A virtual environment is a private folder that holds this project's Python packages, so they don't mix with anything else on your computer. You create it once.

- **Windows:** run `python -m venv venv`
- **macOS / Linux:** run `python3 -m venv venv`

This makes a new folder called `venv` inside `freeparking`. Nothing is printed when it works.

### 2.3 Activate the virtual environment

Activating tells the terminal to use the project's private Python. **Do this every time you open a new terminal** for this project.

- **Windows PowerShell:** run `.\venv\Scripts\Activate.ps1`
- **Windows Command Prompt (cmd):** run `venv\Scripts\activate.bat`
- **macOS / Linux:** run `source venv/bin/activate`

When it works, the terminal prompt starts with `(venv)`.

> **If PowerShell says "running scripts is disabled on this system":** run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, then run `.\venv\Scripts\Activate.ps1` again. You only need to do this once per computer.

### 2.4 Install the dependencies

With the virtual environment active (you see `(venv)`):

Run: `pip install -r requirements.txt`

This downloads Kivy, FastAPI, scikit-learn and the other packages listed in `requirements.txt`. It takes a minute or two.

---

## 3. Running the application

Before running anything, check two things:
- the terminal is inside the `freeparking` folder
- the prompt starts with `(venv)`; if it doesn't, repeat step 2.3

### Option A: One command (recommended for trying it out)

Run: `python -m mobile.main`

The app window opens. It also starts the backend automatically in the background, so nothing else is needed. The first time, the backend creates `database/freeparking.db` and fills it with demo data. Log in with one of the demo accounts in section 4.

To quit, close the app window.

### Option B: Backend and app separately (how it would be deployed)

This uses two terminals. Activate the virtual environment in both (step 2.3).

**Terminal 1: start the backend**

Run: `uvicorn backend.main:app --reload`

Leave this terminal open; the backend runs until you press `Ctrl` + `C`. To check that it's working, open http://127.0.0.1:8000/docs in a browser. That page lists every endpoint and has a "Try it out" button for each one.

**Terminal 2: start the app and connect it to that backend**

- **Windows PowerShell:**
  1. Run: `$env:FREEPARKING_API_URL = "http://127.0.0.1:8000"`
  2. Run: `python -m mobile.main`
- **Windows Command Prompt (cmd):**
  1. Run: `set FREEPARKING_API_URL=http://127.0.0.1:8000`
  2. Run: `python -m mobile.main`
- **macOS / Linux:**
  - Run: `FREEPARKING_API_URL=http://127.0.0.1:8000 python -m mobile.main`

---

## 4. Using the app

### Demo accounts

| Username | Password | Role |
|---|---|---|
| `demo` | `password123` | Student (Commuter pass, 120 reward points) |
| `admin` | `admin123` | Administrator |

You can also create your own account on the **Sign up** screen. Passwords need at least 8 characters, including a letter and a number.

### Screens

- **Map:** live lot availability, refreshed every 3 seconds. Lots are colored green (open), orange (filling up) or red (almost full). Pick a building under **Going to** and the app recommends the best lot, weighing open space, walking distance and your parking pass. **Other options** shows the next-best lots. Click any lot to see:
  - its current count, and how long ago its sensor reported
  - predictions for the next 3 hours
  - upcoming events that affect it
  - an **I parked here** button that earns reward points (emptier lots give more)
- **Events:** upcoming events that affect parking, with their location and the affected lots.
- **Rewards:** your points, rewards you can redeem, and your redemption history.
- **Alerts:** your notifications. A pop-up also appears when a new one arrives. You get:
  - a warning when one of your usual lots is almost full
  - new events
  - new rewards
- **Account:**
  - your parking pass
  - which alerts you want
  - **two-step login**, which works with any authenticator app such as Google Authenticator, Microsoft Authenticator or Authy
  - **Admin Tools** (for administrators)
- **Admin Tools** (log in as `admin`):
  - change each lot's size and required pass
  - add, edit or delete events and rewards
  - see how accurate the prediction model is, and retrain it

### Keyboard shortcuts (for demos)

| Keys | Action |
|---|---|
| `Ctrl` + `+` / `Ctrl` + `-` / `Ctrl` + `0` | Make the interface bigger / smaller / default size |
| `F11` | Toggle fullscreen |
| `Ctrl` + `R` | Demo mode only: cycle simulated traffic: normal → rush hour (lots fill up) → leaving (lots empty) → normal |

---

## 5. Demo mode vs. live mode

The system is complete. To run for real, it only needs two kinds of real data: **live counts from lot sensors** and **historical parking records** for the prediction model.

| | Demo mode (default) | Live mode |
|---|---|---|
| Turn on with | nothing (`FREEPARKING_DEMO=1`) | `FREEPARKING_DEMO=0` |
| Live lot counts | simulated cars moving in and out | `POST /sensors/readings` from the lots' sensors |
| New database contains | lots, buildings, demo accounts, events and rewards | lots and buildings only |
| Prediction model learns from | simulated semester (until real history exists) | real history in the database |

### 5.1 Connecting the lot sensors (live counts)

1. Choose a secret key, then start the backend in live mode with it. In PowerShell, with the virtual environment active:
   1. Run: `$env:FREEPARKING_DEMO = "0"`
   2. Run: `$env:FREEPARKING_SENSOR_KEY = "a-long-random-secret"` (use your own secret)
   3. Run: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
2. Each sensor or gate counter sends readings, with the key in the `X-Sensor-Key` header. Two kinds of sensor are supported. A request looks like this:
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

Each reading does three things:
- updates the map
- is saved to the `availability_history` table every 5 minutes, which is what the model learns from
- triggers "almost full" alerts when needed

If a lot's sensor stops reporting for 15 minutes, the app warns that its count may be out of date.

Lot ids are on the Admin page, in the order of `data_files/lots.txt`. The capacities and pass types in that file are sample values. Correct them on the Admin page, or edit the file before the database is first created.

### 5.2 Loading historical data (predictions)

1. Run: `python -m prediction.import_history past_records.csv` (use the name of your CSV file)
2. Run: `python -m prediction.model` (retrains the model on the imported data and prints its accuracy)

The CSV needs these columns:
- `timestamp`
- `lot_id` or `lot_name`
- `available` or `occupied`
- `total` (optional)

Readings can be at any interval. Importing the same file twice is safe. `prediction/data/parking_history.csv` is an example in this format.

Once the database holds **14 or more days** of history (imported or from sensors), training uses it instead of the simulated semester. The backend also retrains itself every 24 hours, and an admin can retrain from the Admin page. The training report prints the accuracy; NFR-3.3.3 requires at least 75%.

### 5.3 First administrator in live mode

A live database starts with no accounts, so create the first administrator:

Run: `python -m database.create_admin <username> <email>`

Replace `<username>` and `<email>` with real values, for example `python -m database.create_admin parkingadmin admin@sdstate.edu`. It then asks you to type a password twice.

---

## 6. Configuration

All settings are environment variables. Every one is optional.

| Variable | Default | Purpose |
|---|---|---|
| `FREEPARKING_API_URL` | *(unset)* | **App:** URL of the backend. If it is unset, the app starts the backend itself. |
| `FREEPARKING_CA_CERT` | *(unset)* | **App:** certificate file to trust, if the backend uses a self-signed HTTPS certificate |
| `FREEPARKING_DEMO` | `1` | **Backend:** `1` = demo mode, `0` = live mode (see section 5) |
| `FREEPARKING_SENSOR_KEY` | *(unset)* | Secret key that sensors must send. If it is unset, the sensor endpoint is off. |
| `FREEPARKING_DB` | `database/freeparking.db` | SQLite database file |
| `FREEPARKING_BACKUP_DIR` | `database/backups` | Where backups go |
| `FREEPARKING_BACKUP_INTERVAL_HOURS` | `1` | How often to back up the database (`0` = never). NFR-3.1.4 asks for hourly. |
| `FREEPARKING_BACKUP_KEEP` | `48` | How many backups to keep |
| `FREEPARKING_RETRAIN_INTERVAL_HOURS` | `24` | How often to retrain the model once there's real history (`0` = only by hand) |
| `FREEPARKING_PUSH_WEBHOOK` | *(unset)* | URL of a third-party push service. Every notification is also POSTed there as JSON. |
| `FREEPARKING_SENSOR_STALE_MINUTES` | `15` | How long without a sensor report before a lot is marked out of date |
| `FREEPARKING_HISTORY_INTERVAL_MINUTES` | `5` | How often a lot's count is saved to the history |
| `FREEPARKING_SESSION_DAYS` / `FREEPARKING_ADMIN_SESSION_HOURS` | `7` / `12` | How long a login lasts, for users and for administrators |

**HTTPS (NFR-3.2.4).** Uvicorn can serve HTTPS directly. With a certificate (`cert.pem`) and its key (`key.pem`) in the project folder:

Run: `uvicorn backend.main:app --host 0.0.0.0 --port 443 --ssl-keyfile key.pem --ssl-certfile cert.pem`

You can also put the backend behind a reverse proxy such as nginx or Caddy. Either way, set the app's `FREEPARKING_API_URL` to the `https://` address.

### Maintenance commands

| Command | What it does |
|---|---|
| `python -m database.database --reset` | Deletes the database and recreates it with fresh starting data |
| `python -m database.backup` | Makes a backup now. To restore one, stop the backend and copy the backup over `database/freeparking.db`. |
| `python -m database.create_admin <user> <email>` | Creates an administrator, or makes an existing account one |
| `python -m prediction.import_history <file.csv>` | Imports historical parking records |
| `python -m prediction.model` | Retrains the prediction model and prints its accuracy. Add `--source database` or `--source simulated` to choose the data. |

---

## 7. Running the tests

With the virtual environment active, inside the `freeparking` folder:

Run: `python -m unittest discover tests -v`

There are 46 tests, and the last line should say `OK`. They cover:
- accounts, login lockout, sessions and two-step login
- sensors, live counts and history
- recommendations, check-ins, notifications and rewards
- admin tools
- backups
- importing history and training the model

Each test uses its own temporary database, so your data is never touched.

---

## 8. Project structure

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

## 9. How the implementation meets the design document

| Design document item | Where it's implemented |
|---|---|
| FR-2: fetch and display map info with current availability and updates | `POST /sensors/readings` → `availability_service`; the map polls `GET /lots` every 3 s |
| FR-4: predict capacity for the next few hours from past data | `prediction/` random forest, trained on `availability_history`; `GET /lots/{id}/predictions` |
| FR-5: administrators maintain parking information | Admin Tools: lots, events, rewards and the model (`/admin/...`, admin-only) |
| NFR-3.1.1: 60 fps, account info in under 2 s | Map drawn straight onto the canvas (text as textures, not widgets); live updates fetched on a background thread |
| NFR-3.1.2: works on throttled Fast 3G | Small JSON responses, gzip compression, 10 s timeouts |
| NFR-3.1.4: hourly backups, hashed passwords, encrypted communication | `scheduler` + `database/backup.py`; salted PBKDF2-SHA256; HTTPS (section 6) |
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

# Willow Clinic

A mobile-friendly walk-in queue for general medicine, pediatrics and dentistry. No patient names or contact details are requested.

## Start with Redis

Install Docker with Compose. From this directory run

```sh
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
```

Open http://localhost:8000/ for patients and http://localhost:8000/desk/ for staff. A fresh installation has no accounts. Sign in at the desk using the account you just created. Use a separate browser profile for each patient. Run `docker compose down` to stop. SQLite data persists in the clinic-data volume.

## Try it on a phone

On a trusted private network, create a .env file alongside compose.yaml. Replace the example address with your computer's Wi-Fi IPv4 address. Generate a private key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

```ini
CLINIC_IP=192.168.1.50
PATIENT_URL=http://192.168.1.50:8076/
SECRET_KEY=replace-with-your-random-key
```

Run `docker compose --profile wifi up --build -d`. Open http://localhost:8000/desk/ on the laptop and scan the QR code on your phone. The Wi-Fi listener serves patient routes only. Staff and Redis stay off the LAN. Use test data only on a trusted network with HTTP. If Windows blocks inbound connections, allow TCP 8076 on the private Wi-Fi network from the local subnet only.

## Test live updates

With an empty general medicine queue, install Node.js and Chrome and run `npm install --no-save playwright-core`. Set DESK_PASSWORD, DESK_USER, PATIENT_URL and STAFF_URL in your environment. For Compose, use http://localhost:8000/desk/ as STAFF_URL. Run `node check-live.cjs`. This books and completes one test visit using two browser contexts with polling disabled. Each remote change must produce a WebSocket frame.

## Local single-process mode

From PowerShell with Python 3.11 or newer installed

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe -m uvicorn clinic.asgi:application --ws wsproto --port 8000
```

Without REDIS_URL, Channels uses an in-memory layer. To connect a separate Redis server set `$env:REDIS_URL="redis://127.0.0.1:6379/0"` before starting Uvicorn.

## Follow a booking

1. Select a department and book a token. Refreshing restores the ticket through the Django session. Clearing cookies or signing out removes access. A waiting patient can leave the queue.
2. At the staff desk, select the same department and call the next token. The patient's screen updates. Finish the consultation before calling another token.
3. Edit SERVICES in clinic/models.py to change room names and minutes per visit. Estimates count waiting patients ahead plus the current consultation at full duration. Token numbers increase continuously per department.

## Implementation and tests

- clinic/views.py wraps mutations in a short transaction. SQLite IMMEDIATE mode obtains the writer lock before reading the last number. Unique constraints guard against duplicate numbers, concurrent active tickets for one visitor and multiple current patients in a department. Staff actions check the expected token to prevent stale clicks.
- After commit, Channels sends a refresh event to the lobby group. clinic/asgi.py validates WebSocket origins. Browsers fetch their own session-specific state over HTTP, reconnect after disconnection and refresh every 15 seconds as a fallback. Redis carries notifications. SQLite stores the tickets.
- Run `docker compose exec web python manage.py test clinic` for tests with Redis, or `python manage.py test clinic` in an activated virtual environment for local tests. Use a separate test environment because the channel group is shared. Tests use a separate SQLite file and cover simultaneous requests, repeated bookings, authorization, cancellation, staff transitions and socket updates.
- This is a learning project. Before clinical use, implement HTTPS, secure cookies, rate limiting, account and session recovery, retention policies, monitoring and a privacy review. For higher write volume, move to PostgreSQL and lock a persistent per-department counter row inside the transaction before allocating numbers. SQLite serializes writers across departments.

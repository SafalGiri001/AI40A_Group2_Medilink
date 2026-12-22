# MediLink

## Setting up the database

The application does not create tables when it starts. Create them once, from
the project root:

```
python setup_db.py
```

This creates all MediLink tables if they do not exist (users, patients,
emergency contacts, hospitals, doctors and their profile tables, appointments,
specialties, trauma centers, prescriptions, drug interactions, first aid
guides, health history, conflict overrides and the medical report vault tables
including `vault_records`, `vault_share_links`, `vault_audit_logs` and
`patient_health_profiles`), and adds the administrator account from
`ADMIN_EMAIL` and `ADMIN_PASSWORD` when that account is missing. It has to run
with an account that may create tables; the application itself only needs to
read and write rows, which is what `scripts/create_app_user.sql` grants.

After pulling changes to an existing local database, run `python setup_db.py`
again before starting the app. It adds any new vault tables and columns in
place; without them the dashboard and vault pages return a "setup required"
503 response.

## Seeding the database

The Doctor Search page and the Facility Map read their data from the
database. To fill it with sample data, run this from the project root:

```
python seed.py
```

The script creates any missing tables, then inserts or updates in place 24
sample doctors across 7 specialties, 28 verified trauma centers, 26 non-trauma
directory hospitals with normalized services, departments and facilities, 8
doctor-linked mirror rows and 58 pharmacies (92 rows in `hospitals` in total),
the demo patient accounts, emergency contacts, 61 drug interaction rules and
first aid guides. It prints a confirmation when it finishes. Running it again
updates those same rows in place instead of duplicating them, and rows that are
not part of the sample data are left untouched.

The schema stores hospital services, departments and facilities in normalized
child tables (`hospital_services`, `hospital_departments`,
`hospital_facilities`), doctor specialties in `specialties` /
`doctor_specialties`, and patient allergies only in
`patient_health_profiles`. `python setup_db.py` migrates legacy duplicate
columns and reruns safely.

Pass `--reset` to delete the doctors, specialties and trauma centers that are
not part of the sample data:

```
python seed.py --reset
```

The same command is available as `flask seed` and `flask seed --reset`.

## Running the app on your local network

Start the app with `python app.py`. It listens on `0.0.0.0:5000` by default,
so devices on the same Wi-Fi network can open `http://<your-computer-ip>:5000`
instead of only `http://127.0.0.1:5000`.

Find your computer's LAN IP with `ipconfig getifaddr en0` on macOS or
`ipconfig` on Windows, then share that URL with the other device. If the page
does not load, allow incoming connections for Python or port 5000 in the
operating system firewall.

Set `FLASK_HOST=127.0.0.1` in `.env` to restrict access to this computer, or
change `FLASK_PORT` if port 5000 is already in use. Browsers only allow
geolocation on HTTPS or localhost, so the map's location button may require
the localhost URL even when the rest of the site works over the LAN IP.

The app runs the doctor, specialty and trauma center sync every time it starts,
so every machine that runs the app shows the same doctors. It only inserts and
updates; rows that are not part of the sample data are removed only by
`--reset`. Set `SYNC_SEED_ON_START=0` to turn the startup sync off, for example
when the app points at a shared database. If the tables are missing or the sync
fails, the app logs the error and keeps starting.

## Emergency QR card

The Emergency QR page at `/emergency-qr` stores saved details in
`patient_health_profiles` and the QR token version in
`users.emergency_qr_version`. Existing databases need to run `python setup_db.py`
once after pulling this update so the new columns and table are created in
place. Allergies are stored canonically in `patient_health_profiles`; any legacy
`users.allergies` values are migrated there and the duplicate column is
dropped.

Audit events for the emergency QR page are written to `LOG_FILE` (default
`instance/logs/medilink.log`) at `LOG_LEVEL` (default `INFO`). Both can be set
in `.env`.

## Finding nearby trauma centers

Open the Facility Map and choose the **Trauma Centers** filter. The page asks
for your location, then lists the trauma centers nearest to you with the
distance in kilometres and marks each one on the map in red.

Selecting a center shows its address, phone number, trauma level and 24/7
emergency status; missing fields read "Not available". **Start Navigation**
opens Google Maps directions from your location to that center in a new tab.

If location access is denied, the map falls back to the Kathmandu city view and
says so. The same data is available as JSON from
`/api/trauma-centers?lat=<latitude>&lng=<longitude>`, sorted nearest first.

## Admin portal

Administrators can open the read-only admin portal after signing in:

- `/admin` — live totals and recent user registrations
- `/admin/users` — registered accounts with role and registration date
- `/admin/hospitals` — hospitals, pharmacies, trauma centers and doctors
- `/admin/emergency` — emergency contacts and facility counts

Every admin route requires the `admin` role. These pages only display live
database data with search and category filtering; editing actions, health-record
audit logs, MediBot logs, live QR management and hotline routing are not enabled
yet.

## Running the tests

The automated tests use Python's built-in `unittest` module. Most route
tests mock the database and external HTTP calls and use Flask's test client.
The integration tests in `tests/test_model_mysql_integration.py` exercise the
shared `Database` layer, `VaultModel` and `PrescriptionModel` against a real
MySQL database; they run automatically when MySQL is reachable and the schema
has been created with `python setup_db.py`, and skip otherwise.

With the virtual environment active, run the whole suite from the project root:

```
python -m unittest discover -s tests -t . -q
```

To run a single module while working on one area:

```
python -m unittest tests.test_login -v
```

### Continuous integration and coverage

GitHub Actions runs the same test suite on every push and pull request
(`.github/workflows/tests.yml`), provisioning a MySQL 8.0 service and running
`python setup_db.py` first so the integration tests execute there too. To
measure test coverage locally, install the development requirements and run
the suite under `coverage`:

```
pip install -r requirements-dev.txt
coverage run --source=app -m unittest discover -s tests -t . -q
coverage report -m
```

## Architecture and security

MediLink follows a three-tier MVC layout: routes define URL maps, controllers
handle request validation and responses, models own SQL through the shared
database layer, and Jinja templates render pages. Blueprints group each feature
(auth, dashboard, doctors, map, vault, prescriptions, emergency, admin and
MediBot).

Security and privacy controls include:

- Secret-key validation and fail-fast startup checks; optional TLS for MySQL.
- CSRF protection on every server POST form and JSON endpoint, session cookie
  hardening (`HttpOnly`, `SameSite=Lax`, configurable `Secure`) and POST-only
  logout.
- Rate limits for login, signup, password change and MediBot chat.
- Security headers on every response: CSP, `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy`.
- `Cache-Control: no-store` on authenticated and sensitive pages so personal
  health data is not left in browser caches.
- Private upload storage with file-signature, size and ownership validation.
- Custom 403/404/405/413/500 pages for browsers and JSON error bodies for
  `/api/` routes, with application errors written to `LOG_FILE`.
- Passwords stored as Werkzeug hashes; the admin portal is role-guarded and
  read-only.

## Data verification

Dataset audits and their limitations are documented separately. They record
internal consistency checks and explicit manual follow-ups, not full clinical
validation or first-party confirmation of every row:

- [TRAUMA_DATA_VERIFICATION.md](TRAUMA_DATA_VERIFICATION.md) — 28 trauma center
  rows with per-facility sources, verification dates and manual confirmation
  items.
- [HOSPITAL_DIRECTORY_DATA_VERIFICATION.md](HOSPITAL_DIRECTORY_DATA_VERIFICATION.md)
  — 26 non-trauma directory hospitals; internal consistency checks pass, while
  per-row external source confirmation is still required.
- [PRESCRIPTION_DATA_VERIFICATION.md](PRESCRIPTION_DATA_VERIFICATION.md) — 61
  drug interaction rules and 53 name aliases; structural checks pass, while
  clinical citation and pharmacist review are still required.

## Licence and third-party notices

MediLink's own code is released under the MIT License — see [LICENSE](LICENSE).
Third-party libraries, CDN assets and data services (Flask, PyMySQL, Lucide,
Leaflet, Google Fonts, OpenStreetMap, OSRM and others) remain under their own
licenses; the full list with attributions is in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Accessibility

The shared layout (`app/templates/base.html`) includes a skip-to-content link,
landmark elements and `aria-label` text on icon-only controls. Focus rings use
`focus-visible` styling, colour contrast is defined through shared light and
dark theme tokens, and animations respect the `prefers-reduced-motion` media
query.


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
guides, health history, conflict overrides, account security and signup
verification tables (`password_reset_tokens`, `mfa_codes`,
`email_verification_codes`, `password_reset_codes`), and the medical report
vault tables including `vault_records`, `vault_share_links`,
`vault_audit_logs`, `patient_health_profiles` and `feedback` /
`user_feedback`), and adds the administrator account from
`ADMIN_EMAIL` and `ADMIN_PASSWORD` when that account is missing. It has to run
with an account that may create tables; the application itself only needs to
read and write rows, which is what `scripts/create_app_user.sql` grants.

After pulling changes to an existing local database, run `python setup_db.py`
again before starting the app. It adds any new vault and account security
tables and columns in place, including `users.mfa_enabled`; without them the
dashboard and vault pages return a "setup required" 503 response and login
security features cannot work.

## Account security

- Passwords are stored as salted Werkzeug hashes (never plain text).
- **Signup verification**: new accounts receive a 6-digit code at
  `/verify-email`; unverified accounts cannot log in until the code is entered.
- **Forgot password** at `/forgot-password` emails a single-use reset link.
  Links expire after `PASSWORD_RESET_EXPIRY_MINUTES` (default 30), reuse of the
  old password is rejected, and a confirmation is shown on the login page after
  a successful reset.
- **Optional MFA** (two-step verification) can be enabled or disabled from the
  Profile page after confirming the current password. When enabled, login sends
  a 6-digit code by email that expires after `MFA_CODE_EXPIRY_MINUTES` (default
  10) and is locked after `MFA_MAX_ATTEMPTS` (default 5) wrong tries.
- Signed-in sessions end automatically after `SESSION_TIMEOUT_MINUTES` (default
  30) of inactivity, both on the server and in the browser.
- Failed logins, rate limits, expired sessions and unauthorized access attempts
  are logged to `LOG_FILE` under the `medilink.auth` logger.

Signup verification, password reset and MFA emails all share the `SMTP_*`
settings in `.env` (legacy `MAIL_*` names are accepted as aliases). When
`SMTP_HOST` is empty during local development, signup codes are printed to the
server console and reset/MFA emails are written to `LOG_FILE` instead.
Run `python setup_db.py` once after pulling this update to create
`password_reset_tokens`, `mfa_codes`, `email_verification_codes` and the
`users.mfa_enabled` / `users.profile_photo` / `users.email_verified` columns.

## Seeding the database

The Doctor Search page and the Facility Map read their data from the
database. To fill it with sample data, run this from the project root:

```
python seed.py
```

The script creates any missing tables, then inserts or updates in place 24
sample doctors across 7 specialties, 28 verified trauma centers, the demo patient
accounts, emergency contacts, drug interaction rules and first aid guides. It
prints a confirmation when it finishes. Running it again updates those same
rows in place instead of duplicating them, and rows that are not part of the
sample data are left untouched.

Pass `--reset` to delete the doctors, specialties and trauma centers that are
not part of the sample data:

```
python seed.py --reset
```

The same command is available as `flask seed` and `flask seed --reset`.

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
place and existing allergies are copied into `users.allergies`.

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

## Signup verification emails

Signup sends a 6-digit verification code through the shared SMTP settings (see
`SMTP_*` in `.env.example`). For local development it can use a Mailtrap
sandbox inbox:

```
SMTP_HOST=sandbox.smtp.mailtrap.io
SMTP_PORT=587
SMTP_USER=<from Mailtrap>
SMTP_PASSWORD=<from Mailtrap>
SMTP_FROM=medilink@test.local
```

Codes expire after `VERIFICATION_CODE_TTL_MINUTES` (default 15) and lock after
`VERIFICATION_MAX_ATTEMPTS` (default 5) wrong guesses. When `SMTP_HOST` is
empty the codes are printed to the server console instead of being emailed.

## Admin portal

Administrators get a separate Admin Console after signing in, with its own dark
sidebar, topbar and profile menu instead of the patient portal layout. Admins
are redirected from `/dashboard` and patient-only pages to the matching admin
page:

- `/admin` — dashboard with live totals and recent user registrations
- `/admin/healthcare` — manage hospitals, pharmacies, trauma centers and doctors
- `/admin/users` — registered accounts with role and registration date
- `/admin/reviews` — moderate doctor reviews and user feedback
- `/admin/emergency` — emergency contacts and facility counts
- `/admin/profile` — admin account details, name/email update and password change

Every admin route requires the `admin` role. Legacy links such as
`/admin/hospitals` and `/admin?tab=users` redirect to the pages above. Health-record
audit logs, MediBot logs, live QR management and hotline routing are not enabled
yet.

## Running the tests

The automated tests use Python's built-in `unittest` module. Most route tests
mock the database and external HTTP calls and use Flask's test client. The
integration tests in `tests/test_model_mysql_integration.py` exercise the
shared `Database` layer, `VaultModel` and `PrescriptionModel` against a real
MySQL database; they run automatically when MySQL is reachable and the schema
has been created with `python setup_db.py`, and skip otherwise.

With the virtual environment active, run the whole suite from the project root:

```
python -m unittest discover -s tests -t . -q
```

To run a single module while working on one area:

```
python -m unittest tests.test_login_flow -v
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

## Licence and third-party notices

MediLink's own code is released under the MIT License — see [LICENSE](LICENSE).
Third-party libraries, CDN assets and data services (Flask, PyMySQL, Lucide,
Leaflet, Google Fonts, OpenStreetMap, OSRM and others) remain under their own
licenses; the full list with attributions is in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Accessibility

The shared layout (`app/templates/base.html`) includes a skip-to-content link
to the focusable `#main-content` region, landmark elements and `aria-label`
text on icon-only controls. Focus rings use `focus-visible` styling, colour
contrast is defined through shared light and dark theme tokens, and animations
respect the `prefers-reduced-motion` media query.


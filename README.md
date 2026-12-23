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
guides, health history, conflict overrides, account security tables
`password_reset_tokens` and `mfa_codes`, and the medical report vault tables
including `vault_records`, `vault_share_links`, `vault_audit_logs` and
`patient_health_profiles`), and adds the administrator account from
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

Set the `MAIL_*` variables in `.env` to send real email over SMTP. When
`MAIL_SERVER` is empty during local development, reset links and verification
codes are written to `LOG_FILE` instead so the flows can be tested locally.
Run `python setup_db.py` once after pulling this update to create
`password_reset_tokens`, `mfa_codes` and the `users.mfa_enabled` column.

## Seeding the database

The Doctor Search page and the Interactive Map read their data from the
database. To fill it with sample data, run this from the project root:

```
python seed.py
```

The script creates any missing tables, then inserts or updates in place 24
sample doctors across 7 specialties, 12 sample trauma centers, the demo patient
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

Open the Interactive Map and choose the **Trauma Centers** filter. The page asks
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


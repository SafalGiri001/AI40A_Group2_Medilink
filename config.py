import os

from dotenv import load_dotenv

load_dotenv()


def _first_env(environ, *names, default=""):
    for name in names:
        value = environ.get(name)
        if value is not None and value.strip():
            return value.strip()
    return default


def _env_bool(environ, *names, default=False):
    value = _first_env(environ, *names, default="")
    if not value:
        return default
    return value.lower() not in ("0", "false", "no", "off")


def email_settings(environ=None):
    environ = os.environ if environ is None else environ
    username = _first_env(environ, "SMTP_USER", "MAIL_USERNAME")
    sender = (
        _first_env(environ, "SMTP_FROM", "MAIL_DEFAULT_SENDER")
        or username
        or "no-reply@medilink.local"
    )
    return {
        "host": _first_env(environ, "SMTP_HOST", "MAIL_SERVER"),
        "port": int(_first_env(environ, "SMTP_PORT", "MAIL_PORT", default="587")),
        "use_tls": _env_bool(
            environ, "SMTP_USE_TLS", "MAIL_USE_TLS", default=True
        ),
        "use_ssl": _env_bool(
            environ, "SMTP_USE_SSL", "MAIL_USE_SSL", default=False
        ),
        "username": username,
        "password": _first_env(environ, "SMTP_PASSWORD", "MAIL_PASSWORD"),
        "sender": sender,
        "timeout": float(
            _first_env(environ, "SMTP_TIMEOUT", "MAIL_TIMEOUT_SECONDS", default="10")
        ),
    }


SECRET_KEY = os.getenv("SECRET_KEY")

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE")
MYSQL_CHARSET = os.getenv("MYSQL_CHARSET", "utf8mb4")
MYSQL_CONNECT_TIMEOUT = int(os.getenv("MYSQL_CONNECT_TIMEOUT", "10"))

MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA")
MYSQL_SSL_CERT = os.getenv("MYSQL_SSL_CERT")
MYSQL_SSL_KEY = os.getenv("MYSQL_SSL_KEY")
MYSQL_SSL_VERIFY = os.getenv("MYSQL_SSL_VERIFY", "1").lower() not in ("0", "false", "no")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

REMEMBER_SESSION_DAYS = int(os.getenv("REMEMBER_SESSION_DAYS", "30"))
SESSION_TIMEOUT_MINUTES = int(os.getenv("SESSION_TIMEOUT_MINUTES", "30"))
LOGIN_RATE_LIMIT = os.getenv("LOGIN_RATE_LIMIT", "5 per minute")
PASSWORD_RATE_LIMIT = os.getenv("PASSWORD_RATE_LIMIT", "5 per minute")
SIGNUP_RATE_LIMIT = os.getenv("SIGNUP_RATE_LIMIT", "10 per minute")
FEEDBACK_RATE_LIMIT = os.getenv("FEEDBACK_RATE_LIMIT", "5 per minute")
PASSWORD_RESET_RATE_LIMIT = os.getenv("PASSWORD_RESET_RATE_LIMIT", "5 per minute")
PASSWORD_RESET_EXPIRY_MINUTES = int(
    os.getenv("PASSWORD_RESET_EXPIRY_MINUTES", "30")
)
MFA_CODE_EXPIRY_MINUTES = int(os.getenv("MFA_CODE_EXPIRY_MINUTES", "10"))
MFA_MAX_ATTEMPTS = int(os.getenv("MFA_MAX_ATTEMPTS", "5"))
MFA_RATE_LIMIT = os.getenv("MFA_RATE_LIMIT", "5 per minute")
VERIFY_RATE_LIMIT = os.getenv("VERIFY_RATE_LIMIT", "10 per minute")
RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
SYNC_SEED_ON_START = os.getenv("SYNC_SEED_ON_START", "1") == "1"
FLASK_DEBUG = os.getenv("FLASK_DEBUG") == "1"
# Leave off for local HTTP development; set to 1 when the app is served over HTTPS.
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"

# Outgoing account emails: signup verification, password reset links and
# two-step verification codes all share one SMTP configuration. SMTP_* takes
# precedence, with MAIL_* kept as backward-compatible aliases. When no host is
# configured, emails are logged locally instead of sent.
_EMAIL = email_settings()
SMTP_HOST = MAIL_SERVER = _EMAIL["host"]
SMTP_PORT = MAIL_PORT = _EMAIL["port"]
SMTP_USE_TLS = MAIL_USE_TLS = _EMAIL["use_tls"]
SMTP_USE_SSL = MAIL_USE_SSL = _EMAIL["use_ssl"]
SMTP_USER = MAIL_USERNAME = _EMAIL["username"]
SMTP_PASSWORD = MAIL_PASSWORD = _EMAIL["password"]
SMTP_FROM = MAIL_DEFAULT_SENDER = _EMAIL["sender"]
SMTP_TIMEOUT = MAIL_TIMEOUT_SECONDS = _EMAIL["timeout"]

# Uploaded prescriptions stay outside the static folder so they are never
# served without an ownership check.
PRESCRIPTION_UPLOAD_DIR = os.getenv(
    "PRESCRIPTION_UPLOAD_DIR",
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "instance", "prescriptions"
    ),
)
PRESCRIPTION_MAX_UPLOAD_MB = int(os.getenv("PRESCRIPTION_MAX_UPLOAD_MB", "5"))

# Profile pictures are kept outside static and served only to their owner.
PROFILE_PHOTO_DIR = os.getenv(
    "PROFILE_PHOTO_DIR",
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "instance", "profile_pictures"
    ),
)
PROFILE_PHOTO_MAX_UPLOAD_MB = int(os.getenv("PROFILE_PHOTO_MAX_UPLOAD_MB", "2"))
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FILE = os.getenv(
    "LOG_FILE",
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "instance",
        "logs",
        "medilink.log",
    ),
)

# Map directions. Set OPENROUTE_API_KEY to use OpenRouteService; otherwise the
# app uses the three-profile FOSSGIS OSRM instances for walking, bike and car.
OPENROUTE_API_KEY = os.getenv("OPENROUTE_API_KEY", "")
OPENROUTE_DIRECTIONS_URL = os.getenv(
    "OPENROUTE_DIRECTIONS_URL", "https://api.openrouteservice.org/v2/directions"
).rstrip("/")
OSRM_WALK_URL = os.getenv(
    "OSRM_WALK_URL",
    "https://routing.openstreetmap.de/routed-foot/route/v1/driving",
).rstrip("/")
OSRM_BIKE_URL = os.getenv(
    "OSRM_BIKE_URL",
    "https://routing.openstreetmap.de/routed-bike/route/v1/driving",
).rstrip("/")
OSRM_CAR_URL = os.getenv(
    "OSRM_CAR_URL",
    "https://routing.openstreetmap.de/routed-car/route/v1/driving",
).rstrip("/")
ROUTE_REQUEST_TIMEOUT = float(os.getenv("ROUTE_REQUEST_TIMEOUT", "10"))

# Signup verification and password reset codes use the shared SMTP_* settings
# above. Leave SMTP_HOST empty to print codes to the server console instead of
# sending them (local development only).
VERIFICATION_CODE_TTL_MINUTES = int(
    os.getenv("VERIFICATION_CODE_TTL_MINUTES") or "15"
)
VERIFICATION_MAX_ATTEMPTS = int(os.getenv("VERIFICATION_MAX_ATTEMPTS") or "5")
RESET_CODE_TTL_MINUTES = VERIFICATION_CODE_TTL_MINUTES
RESET_CODE_MAX_ATTEMPTS = VERIFICATION_MAX_ATTEMPTS

# MediBot chat assistant. The provider key stays server-side and is never
# exposed to templates or committed to the repository.
MEDIBOT_API_KEY = os.getenv("MEDIBOT_API_KEY", "")
MEDIBOT_API_URL = os.getenv(
    "MEDIBOT_API_URL",
    "https://generativelanguage.googleapis.com/v1beta",
).rstrip("/")
MEDIBOT_MODEL = os.getenv("MEDIBOT_MODEL", "gemini-3.5-flash-lite")
MEDIBOT_TIMEOUT = float(os.getenv("MEDIBOT_TIMEOUT", "10"))
MEDIBOT_MAX_MESSAGE = int(os.getenv("MEDIBOT_MAX_MESSAGE", "1000"))
MEDIBOT_RATE_LIMIT = os.getenv("MEDIBOT_RATE_LIMIT", "20 per minute")

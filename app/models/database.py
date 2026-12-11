from flask import g, has_app_context
from werkzeug.security import generate_password_hash
import config
import pymysql


def _ssl_options():
    """Build the pymysql ssl argument, or None when TLS is not configured."""
    if not (config.MYSQL_SSL_CA or config.MYSQL_SSL_CERT or config.MYSQL_SSL_KEY):
        return None

    options = {
        "check_hostname": config.MYSQL_SSL_VERIFY,
        "verify_mode": config.MYSQL_SSL_VERIFY,
    }

    if config.MYSQL_SSL_CA:
        options["ca"] = config.MYSQL_SSL_CA

    if config.MYSQL_SSL_CERT:
        options["cert"] = config.MYSQL_SSL_CERT

    if config.MYSQL_SSL_KEY:
        options["key"] = config.MYSQL_SSL_KEY

    return options


def _connect():
    """Open a connection to the configured MySQL server."""
    return pymysql.connect(                      # NEW
        host=config.MYSQL_HOST,                  # NEW
        port=config.MYSQL_PORT,                  # NEW
        user=config.MYSQL_USER,                  # NEW
        password=config.MYSQL_PASSWORD,          # NEW
        database=config.MYSQL_DATABASE,          # NEW
        charset=config.MYSQL_CHARSET,
        connect_timeout=config.MYSQL_CONNECT_TIMEOUT,
        cursorclass=pymysql.cursors.DictCursor,  # NEW
        ssl=_ssl_options(),
    )


def close_request_connection(exception=None):
    """Close the connection that was opened for the current request."""
    connection = g.pop("database_connection", None)
    if connection is not None:
        connection.close()


def _check_schema_conflict(db):
    """Stop before altering a table that a different schema already created."""
    for table, column in (
        ("doctors", "name"),
        ("specialties", "name"),
        ("trauma_centers", "name"),
    ):
        table_exists = db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
            (table,),
        )["total"]

        if not table_exists:
            continue

        column_exists = db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s",
            (table, column),
        )["total"]

        if not column_exists:
            raise RuntimeError(
                f"The '{table}' table already exists without a '{column}' column, so it "
                f"was created by a different schema. Drop it (this deletes its rows) or "
                f"migrate it to the MediLink schema, then run this again."
            )


def _ensure_unique_key(db, table, key_name, columns):
    """Add a unique key to a table that was created before the key existed."""
    existing = db.fetch_one(
        "SELECT COUNT(*) AS total FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
        (table, key_name),
    )["total"]

    if not existing:
        db.execute(f"ALTER TABLE {table} ADD UNIQUE KEY {key_name} ({columns})")


def _drop_key(db, table, key_name):
    """Remove a key that a later schema version replaced."""
    existing = db.fetch_one(
        "SELECT COUNT(*) AS total FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
        (table, key_name),
    )["total"]

    if existing:
        db.execute(f"ALTER TABLE {table} DROP INDEX {key_name}")


class Database:
    """Handles all MySQL work for the app."""

    def __init__(self):
        """Reuse the current request's connection, or open a new one."""
        if has_app_context():
            if "database_connection" not in g:
                g.database_connection = _connect()
            self.__connection = g.database_connection
            self.__owns_connection = False
        else:
            self.__connection = _connect()
            self.__owns_connection = True

    def fetch_one(self, query, params=None):   # NEW
        """Run a query and return ONE result (or None)."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        cursor.close()
        return result

    def fetch_all(self, query, params=None):   # NEW
        """Run a query and return ALL results as a list."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        cursor.close()
        return results

    def execute(self, query, params=None):   # NEW
        """Run a query that changes data (INSERT, UPDATE, DELETE)."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        self.__connection.commit()
        cursor.close()

    def close(self):   # NEW
        """Close the connection, unless the current request owns it."""
        if self.__owns_connection:
            self.__connection.close()

    @staticmethod
    def create_tables():
        """Create the database tables if they do not exist yet."""
        db = Database()
        try:
            _check_schema_conflict(db)

            db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) NOT NULL UNIQUE,
                    password VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL DEFAULT 'user',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            admin_email = getattr(config, "ADMIN_EMAIL", None)
            admin_password = getattr(config, "ADMIN_PASSWORD", None)
            if admin_email and admin_password:
                admin = db.fetch_one(
                    "SELECT * FROM users WHERE email = %s", (admin_email,)
                )
                if not admin:
                    db.execute(
                        "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
                        (
                            "Admin",
                            admin_email,
                            generate_password_hash(admin_password),
                            "admin",
                        ),
                    )

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    specialty VARCHAR(80) NOT NULL,
                    qualification VARCHAR(160) NOT NULL,
                    hospital VARCHAR(160) NOT NULL,
                    experience_years INT NOT NULL DEFAULT 0,
                    consultation_fee INT NOT NULL DEFAULT 0,
                    available TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_doctors_name (name)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS specialties (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(80) NOT NULL UNIQUE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS trauma_centers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(160) NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    latitude DOUBLE NOT NULL,
                    longitude DOUBLE NOT NULL,
                    phone VARCHAR(40),
                    trauma_level VARCHAR(40),
                    emergency_24_7 TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_trauma_centers_name (name)
                )
            """)

            has_available = db.fetch_one(
                "SELECT COUNT(*) AS total FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'doctors' "
                "AND COLUMN_NAME = 'available'"
            )["total"]

            if not has_available:
                db.execute(
                    "ALTER TABLE doctors ADD COLUMN available TINYINT(1) NOT NULL DEFAULT 1"
                )

            _ensure_unique_key(db, "doctors", "uq_doctors_name", "name")
            _drop_key(db, "doctors", "uq_doctors_identity")
            _ensure_unique_key(db, "trauma_centers", "uq_trauma_centers_name", "name")
        finally:
            db.close()
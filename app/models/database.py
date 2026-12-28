from contextlib import contextmanager

import pymysql
from flask import g, has_app_context

import config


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
    return pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        database=config.MYSQL_DATABASE,
        charset=config.MYSQL_CHARSET,
        connect_timeout=config.MYSQL_CONNECT_TIMEOUT,
        cursorclass=pymysql.cursors.DictCursor,
        ssl=_ssl_options(),
    )


def close_request_connection(exception=None):
    """Close the connection that was opened for the current request."""
    connection = g.pop("database_connection", None)
    if connection is not None:
        connection.close()


TRAUMA_CENTER_EXTRA_COLUMNS = {
    "facility_type": "VARCHAR(40) NOT NULL DEFAULT 'hospital'",
    "city": "VARCHAR(80) NOT NULL DEFAULT ''",
    "specialty": "VARCHAR(255) NULL",
    "trauma_capability": "VARCHAR(40) NOT NULL DEFAULT 'unverified'",
    "hours_badge": "VARCHAR(80) NOT NULL DEFAULT 'Open 24 hours'",
    "emergency_available": "TINYINT(1) NOT NULL DEFAULT 0",
    "verification_status": "VARCHAR(30) NOT NULL DEFAULT 'unverified'",
    "source_url": "VARCHAR(500) NULL",
    "last_verified": "VARCHAR(20) NULL",
}


def _check_schema_conflict(db):
    """Stop before altering a table that a different schema already created."""
    for table, column in (
        ("doctors", "full_name"),
        ("specialties", "name"),
        ("trauma_centers", "name"),
        ("drug_interactions", "drug_a"),
        ("health_history", "record_type"),
        ("medicine_reminders", "medicine_name"),
        ("medicine_reminder_logs", "action"),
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


def _ensure_foreign_key(db, table, key_name, column, ref_table, on_delete="CASCADE"):
    """Add a foreign key to a table that was created before the key existed."""
    existing = db.fetch_one(
        "SELECT COUNT(*) AS total FROM information_schema.TABLE_CONSTRAINTS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
        "AND CONSTRAINT_NAME = %s AND CONSTRAINT_TYPE = 'FOREIGN KEY'",
        (table, key_name),
    )["total"]

    if not existing:
        db.execute(
            f"ALTER TABLE {table} ADD CONSTRAINT {key_name} FOREIGN KEY ({column}) "
            f"REFERENCES {ref_table} (id) ON DELETE {on_delete}"
        )


def sync_doctor_review_summaries(db):
    """Rebuild stored doctor rating summaries from existing review rows."""
    db.execute(
        """
        UPDATE doctors d
        JOIN (
            SELECT doctor_id, COUNT(*) AS total,
                   ROUND(AVG(rating), 1) AS average
            FROM doctor_reviews
            GROUP BY doctor_id
        ) r ON r.doctor_id = d.id
        SET d.review_count = r.total, d.rating = r.average
        """
    )


PRESCRIPTION_TABLES_SQL = (
    """
    CREATE TABLE IF NOT EXISTS prescriptions (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        doctor_name VARCHAR(150) NOT NULL DEFAULT '',
        hospital_name VARCHAR(150) NOT NULL DEFAULT '',
        prescription_date DATE NOT NULL,
        file_path VARCHAR(255) DEFAULT NULL,
        notes TEXT,
        status VARCHAR(20) NOT NULL DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_prescriptions_user FOREIGN KEY (user_id)
            REFERENCES users (id) ON DELETE CASCADE,
        KEY idx_prescriptions_user_date (user_id, prescription_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS prescription_medicines (
        id INT AUTO_INCREMENT PRIMARY KEY,
        prescription_id INT NOT NULL,
        medicine_name VARCHAR(150) NOT NULL,
        dosage VARCHAR(120) NOT NULL DEFAULT '',
        frequency VARCHAR(120) NOT NULL DEFAULT '',
        duration VARCHAR(120) NOT NULL DEFAULT '',
        instructions VARCHAR(255) NOT NULL DEFAULT '',
        CONSTRAINT fk_prescription_medicines_prescription FOREIGN KEY (prescription_id)
            REFERENCES prescriptions (id) ON DELETE CASCADE,
        KEY idx_prescription_medicines_prescription (prescription_id)
    )
    """,
)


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

        self.__in_transaction = False

    def fetch_one(self, query, params=None):
        """Run a query and return ONE result (or None)."""
        with self.__connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()

    def fetch_all(self, query, params=None):
        """Run a query and return ALL results as a list."""
        with self.__connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    def execute(self, query, params=None):
        """Run a query that changes data (INSERT, UPDATE, DELETE)."""
        try:
            with self.__connection.cursor() as cursor:
                cursor.execute(query, params)
                last_id = cursor.lastrowid
            if not self.__in_transaction:
                self.__connection.commit()
            return last_id
        except Exception:
            self.__connection.rollback()
            raise

    def execute_rowcount(self, query, params=None):
        """Run a modifying query and return how many rows it affected."""
        try:
            with self.__connection.cursor() as cursor:
                cursor.execute(query, params)
                affected = cursor.rowcount
            if not self.__in_transaction:
                self.__connection.commit()
            return affected
        except Exception:
            self.__connection.rollback()
            raise

    @contextmanager
    def transaction(self):
        """Group several writes so they all succeed or all roll back together."""
        self.__in_transaction = True
        try:
            yield self
            self.__connection.commit()
        except Exception:
            self.__connection.rollback()
            raise
        finally:
            self.__in_transaction = False

    def close(self):
        """Close the connection, unless the current request owns it."""
        if self.__owns_connection:
            self.__connection.close()

    @classmethod
    def __create_database(cls):
        """Connect to the server and create the app database if it is missing."""
        database = config.MYSQL_DATABASE.replace("`", "``")
        connection = pymysql.connect(
            host=config.MYSQL_HOST,
            port=config.MYSQL_PORT,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            charset=config.MYSQL_CHARSET,
            connect_timeout=config.MYSQL_CONNECT_TIMEOUT,
            ssl=_ssl_options(),
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
            connection.commit()
        finally:
            connection.close()

    @classmethod
    def create_tables(cls):
        """Create the database and tables if they do not exist yet."""
        cls.__create_database()
        db = cls()
        try:
            from app.models.schema import create_schema

            create_schema(db)
        finally:
            db.close()

    @staticmethod
    def ensure_trauma_centers_schema(db=None):
        """Add verified-facility columns to an existing trauma_centers table."""
        owns_connection = db is None
        if owns_connection:
            db = Database()
        try:
            exists = db.fetch_one(
                "SELECT COUNT(*) AS total FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'trauma_centers'"
            )["total"]
            if not exists:
                return
            Database._ensure_columns(
                db, "trauma_centers", TRAUMA_CENTER_EXTRA_COLUMNS
            )
        finally:
            if owns_connection:
                db.close()

    @staticmethod
    def ensure_hospital_columns(db=None):
        owns_connection = db is None
        if owns_connection:
            db = Database()
        try:
            if not Database._table_exists(db, "hospitals"):
                return
            Database._ensure_columns(
                db,
                "hospitals",
                {
                    "specialty": "VARCHAR(255) DEFAULT NULL",
                    "photo": "VARCHAR(255) DEFAULT NULL",
                },
            )
        finally:
            if owns_connection:
                db.close()

    @staticmethod
    def _ensure_columns(db, table, columns):
        existing = {
            row["Field"] for row in db.fetch_all(f"SHOW COLUMNS FROM {table}")
        }
        for name, definition in columns.items():
            if name not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    @staticmethod
    def _table_exists(db, table):
        return db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
            (table,),
        )["total"]

    @staticmethod
    def _column_exists(db, table, column):
        return db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s",
            (table, column),
        )["total"]

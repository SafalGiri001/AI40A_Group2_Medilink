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
        ("doctors", "full_name"),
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
            self.__connection.commit()
            return last_id
        except Exception:
            self.__connection.rollback()
            raise

    def close(self):   # NEW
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

            db.execute("""
                CREATE TABLE IF NOT EXISTS patients (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT DEFAULT NULL,
                    patient_code VARCHAR(30) NOT NULL UNIQUE,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(120) DEFAULT NULL,
                    phone VARCHAR(40) DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS emergency_contacts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    category VARCHAR(120) NOT NULL,
                    title VARCHAR(160) NOT NULL,
                    description VARCHAR(255) NOT NULL,
                    phone VARCHAR(40) NOT NULL,
                    category_order INT NOT NULL DEFAULT 0,
                    item_order INT NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uniq_category_title (category, title)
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
                CREATE TABLE IF NOT EXISTS hospitals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(160) NOT NULL UNIQUE,
                    address VARCHAR(255) NOT NULL,
                    city VARCHAR(80) NOT NULL DEFAULT 'Kathmandu',
                    phone VARCHAR(50) DEFAULT NULL,
                    lat DECIMAL(9, 6) DEFAULT NULL,
                    lng DECIMAL(9, 6) DEFAULT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    hospital_id INT NOT NULL,
                    full_name VARCHAR(140) NOT NULL,
                    short_name VARCHAR(120) NOT NULL,
                    specialty VARCHAR(160) NOT NULL,
                    qualification VARCHAR(160) NOT NULL DEFAULT '',
                    rating DECIMAL(2, 1) NOT NULL DEFAULT 4.8,
                    review_count INT NOT NULL DEFAULT 0,
                    experience_years INT NOT NULL DEFAULT 5,
                    experience_label VARCHAR(80) NOT NULL,
                    nmc_reg_no VARCHAR(60) NOT NULL,
                    license_no VARCHAR(80) NOT NULL,
                    languages VARCHAR(180) NOT NULL,
                    bio TEXT NOT NULL,
                    image_url VARCHAR(255) NOT NULL,
                    opd_fee_usd INT NOT NULL DEFAULT 50,
                    opd_fee_npr INT NOT NULL DEFAULT 1500,
                    followup_fee_usd INT NOT NULL DEFAULT 30,
                    followup_fee_npr INT NOT NULL DEFAULT 900,
                    followup_days INT NOT NULL DEFAULT 10,
                    clinic_department VARCHAR(180) NOT NULL,
                    clinic_phone_primary VARCHAR(60) NOT NULL,
                    clinic_phone_local VARCHAR(60) NOT NULL,
                    clinic_hours VARCHAR(120) NOT NULL,
                    CONSTRAINT fk_doctors_hospital FOREIGN KEY (hospital_id)
                        REFERENCES hospitals (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_specialties (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    tag_name VARCHAR(100) NOT NULL,
                    CONSTRAINT fk_specialties_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_education (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    icon_name VARCHAR(50) NOT NULL DEFAULT 'graduation-cap',
                    credential_text VARCHAR(200) NOT NULL,
                    CONSTRAINT fk_education_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_insurances (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    insurance_name VARCHAR(120) NOT NULL,
                    CONSTRAINT fk_insurances_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_reviews (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    patient_name VARCHAR(100) NOT NULL,
                    rating INT NOT NULL DEFAULT 5,
                    comment TEXT NOT NULL,
                    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_reviews_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_slots (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    slot_month VARCHAR(20) NOT NULL,
                    slot_day VARCHAR(10) NOT NULL,
                    slot_month_short VARCHAR(10) NOT NULL,
                    slot_date VARCHAR(20) NOT NULL,
                    slot_time VARCHAR(20) NOT NULL,
                    is_booked TINYINT(1) NOT NULL DEFAULT 0,
                    CONSTRAINT fk_slots_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS appointments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_id INT NOT NULL,
                    doctor_id INT NOT NULL,
                    slot_id INT NOT NULL,
                    appointment_date VARCHAR(20) NOT NULL,
                    appointment_time VARCHAR(20) NOT NULL,
                    consultation_type VARCHAR(60) NOT NULL DEFAULT 'OPD Consultation',
                    fee_label VARCHAR(60) NOT NULL,
                    status VARCHAR(30) NOT NULL DEFAULT 'Confirmed',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_appointments_patient FOREIGN KEY (patient_id)
                        REFERENCES patients (id) ON DELETE CASCADE,
                    CONSTRAINT fk_appointments_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE,
                    CONSTRAINT fk_appointments_slot FOREIGN KEY (slot_id)
                        REFERENCES doctor_slots (id) ON DELETE CASCADE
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

            has_qualification = db.fetch_one(
                "SELECT COUNT(*) AS total FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'doctors' "
                "AND COLUMN_NAME = 'qualification'"
            )["total"]

            if not has_qualification:
                db.execute(
                    "ALTER TABLE doctors ADD COLUMN qualification VARCHAR(160) NOT NULL DEFAULT ''"
                )

            _ensure_unique_key(db, "trauma_centers", "uq_trauma_centers_name", "name")
        finally:
            db.close()

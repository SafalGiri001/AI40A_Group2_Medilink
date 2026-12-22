import json
from contextlib import contextmanager

import pymysql
from flask import g, has_app_context
from werkzeug.security import generate_password_hash

import config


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

    @staticmethod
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

    @staticmethod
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
            ssl=Database._ssl_options(),
        )

    @staticmethod
    def close_request_connection(exception=None):
        """Close the connection that was opened for the current request."""
        connection = g.pop("database_connection", None)
        if connection is not None:
            connection.close()

    @staticmethod
    def _check_schema_conflict(db):
        """Stop before altering a table that a different schema already created."""
        for table, column in (
            ("doctors", "full_name"),
            ("specialties", "name"),
            ("trauma_centers", "name"),
            ("drug_interactions", "drug_a"),
            ("health_history", "record_type"),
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

    @staticmethod
    def _ensure_unique_key(db, table, key_name, columns):
        """Add a unique key to a table that was created before the key existed."""
        existing = db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.STATISTICS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
            (table, key_name),
        )["total"]

        if not existing:
            db.execute(f"ALTER TABLE {table} ADD UNIQUE KEY {key_name} ({columns})")

    def __init__(self):
        """Reuse the current request's connection, or open a new one."""
        if has_app_context():
            if "database_connection" not in g:
                g.database_connection = Database._connect()
            self.__connection = g.database_connection
            self.__owns_connection = False
        else:
            self.__connection = Database._connect()
            self.__owns_connection = True

        self.__in_transaction = False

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
            if not self.__in_transaction:
                self.__connection.commit()
            return last_id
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
            ssl=cls._ssl_options(),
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
            cls._check_schema_conflict(db)

            db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) NOT NULL UNIQUE,
                    password VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL DEFAULT 'user',
                    date_of_birth DATE NULL,
                    phone VARCHAR(20) NULL,
                    address VARCHAR(255) NULL,
                    emergency_qr_version INT NOT NULL DEFAULT 0,
                    email_verified TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cls._ensure_columns(
                db,
                "users",
                {
                    "date_of_birth": "DATE NULL",
                    "phone": "VARCHAR(20) NULL",
                    "address": "VARCHAR(255) NULL",
                    "emergency_qr_version": "INT NOT NULL DEFAULT 0",
                    "email_verified": "TINYINT(1) NOT NULL DEFAULT 1",
                },
            )

            db.execute("""
                CREATE TABLE IF NOT EXISTS email_verification_codes (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    code_hash VARCHAR(64) NOT NULL,
                    attempts INT NOT NULL DEFAULT 0,
                    expires_at DATETIME NOT NULL,
                    purpose VARCHAR(20) NOT NULL DEFAULT 'signup',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_email_verification_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    KEY idx_email_verification_user (user_id)
                )
            """)
            cls._ensure_columns(
                db,
                "email_verification_codes",
                {"purpose": "VARCHAR(20) NOT NULL DEFAULT 'signup'"},
            )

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

            db.execute("""
                CREATE TABLE IF NOT EXISTS hospitals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL UNIQUE,
                    facility_type VARCHAR(100) NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    phone VARCHAR(30) NULL,
                    emergency_phone VARCHAR(30) NULL,
                    overview TEXT NULL,
                    city VARCHAR(100) NOT NULL DEFAULT 'Kathmandu',
                    specialty VARCHAR(255) DEFAULT NULL,
                    latitude DECIMAL(10, 7) NOT NULL,
                    longitude DECIMAL(10, 7) NOT NULL,
                    hours_badge VARCHAR(100) NOT NULL DEFAULT 'Hours not confirmed',
                    opd_hours VARCHAR(150) NULL,
                    er_hours VARCHAR(150) NULL,
                    entrance VARCHAR(255) NULL,
                    tags VARCHAR(255) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cls._ensure_columns(
                db,
                "hospitals",
                {"specialty": "VARCHAR(255) DEFAULT NULL"},
            )

            db.execute("""
                CREATE TABLE IF NOT EXISTS hospital_services (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    hospital_id INT NOT NULL,
                    item_order INT NOT NULL DEFAULT 0,
                    name VARCHAR(200) NOT NULL,
                    CONSTRAINT fk_hospital_services_hospital FOREIGN KEY (hospital_id)
                        REFERENCES hospitals (id) ON DELETE CASCADE,
                    KEY idx_hospital_services_hospital (hospital_id, item_order)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS hospital_departments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    hospital_id INT NOT NULL,
                    item_order INT NOT NULL DEFAULT 0,
                    name VARCHAR(200) NOT NULL,
                    tags VARCHAR(255) NOT NULL DEFAULT '',
                    doctor VARCHAR(160) NOT NULL DEFAULT '',
                    role VARCHAR(160) NOT NULL DEFAULT '',
                    CONSTRAINT fk_hospital_departments_hospital FOREIGN KEY (hospital_id)
                        REFERENCES hospitals (id) ON DELETE CASCADE,
                    KEY idx_hospital_departments_hospital (hospital_id, item_order)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS hospital_facilities (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    hospital_id INT NOT NULL,
                    item_order INT NOT NULL DEFAULT 0,
                    name VARCHAR(200) NOT NULL,
                    description VARCHAR(500) NOT NULL DEFAULT '',
                    CONSTRAINT fk_hospital_facilities_hospital FOREIGN KEY (hospital_id)
                        REFERENCES hospitals (id) ON DELETE CASCADE,
                    KEY idx_hospital_facilities_hospital (hospital_id, item_order)
                )
            """)

            cls._normalize_hospital_details(db)
            cls._seed_hospitals(db)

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
                CREATE TABLE IF NOT EXISTS specialties (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(160) NOT NULL UNIQUE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    hospital_id INT NOT NULL,
                    full_name VARCHAR(140) NOT NULL,
                    short_name VARCHAR(120) NOT NULL,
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
                    specialty_id INT NOT NULL,
                    CONSTRAINT fk_specialties_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE,
                    CONSTRAINT fk_doctor_specialties_specialty FOREIGN KEY (specialty_id)
                        REFERENCES specialties (id) ON DELETE CASCADE,
                    UNIQUE KEY uq_doctor_specialty (doctor_id, specialty_id)
                )
            """)
            cls._normalize_doctor_specialties(db)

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
                    user_id INT NULL,
                    patient_name VARCHAR(100) NOT NULL,
                    rating INT NOT NULL DEFAULT 5,
                    comment TEXT NOT NULL,
                    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_reviews_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE,
                    CONSTRAINT fk_reviews_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    UNIQUE KEY uq_doctor_review_user (doctor_id, user_id)
                )
            """)
            cls._ensure_columns(db, "doctor_reviews", {"user_id": "INT NULL"})
            cls._ensure_unique_key(
                db, "doctor_reviews", "uq_doctor_review_user", "doctor_id, user_id"
            )
            cls._ensure_foreign_key(
                db,
                "doctor_reviews",
                "fk_reviews_user",
                "FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE",
            )

            db.execute("""
                CREATE TABLE IF NOT EXISTS doctor_slots (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    doctor_id INT NOT NULL,
                    slot_month VARCHAR(20) NOT NULL,
                    slot_day VARCHAR(10) NOT NULL,
                    slot_month_short VARCHAR(10) NOT NULL,
                    slot_date VARCHAR(20) NOT NULL,
                    slot_time VARCHAR(20) NOT NULL,
                    slot_status VARCHAR(20) NOT NULL DEFAULT 'available',
                    consultation_type VARCHAR(60) NOT NULL DEFAULT 'In-person OPD',
                    CONSTRAINT fk_slots_doctor FOREIGN KEY (doctor_id)
                        REFERENCES doctors (id) ON DELETE CASCADE
                )
            """)

            cls._ensure_columns(
                db,
                "doctor_slots",
                {
                    "slot_status": "VARCHAR(20) NOT NULL DEFAULT 'available'",
                    "consultation_type": "VARCHAR(60) NOT NULL DEFAULT 'In-person OPD'",
                },
            )
            if cls._column_exists(db, "doctor_slots", "is_booked"):
                db.execute(
                    "UPDATE doctor_slots SET slot_status = 'booked' "
                    "WHERE is_booked = 1 AND slot_status = 'available'"
                )

            db.execute("""
                CREATE TABLE IF NOT EXISTS appointments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_id INT NOT NULL,
                    doctor_id INT NOT NULL,
                    slot_id INT NOT NULL,
                    appointment_date VARCHAR(20) NOT NULL,
                    appointment_time VARCHAR(20) NOT NULL,
                    consultation_type VARCHAR(60) NOT NULL DEFAULT 'In-person OPD',
                    fee_label VARCHAR(60) NOT NULL,
                    status VARCHAR(30) NOT NULL DEFAULT 'Demo Reserved',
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
                CREATE TABLE IF NOT EXISTS trauma_centers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(160) NOT NULL,
                    facility_type VARCHAR(40) NOT NULL DEFAULT 'hospital',
                    address VARCHAR(255) NOT NULL,
                    city VARCHAR(80) NOT NULL DEFAULT '',
                    latitude DOUBLE NOT NULL,
                    longitude DOUBLE NOT NULL,
                    phone VARCHAR(40),
                    specialty VARCHAR(255),
                    trauma_level VARCHAR(40),
                    trauma_capability VARCHAR(40) NOT NULL DEFAULT 'unverified',
                    hours_badge VARCHAR(80) NOT NULL DEFAULT 'Open 24 hours',
                    emergency_available TINYINT(1) NOT NULL DEFAULT 0,
                    emergency_24_7 TINYINT(1) NOT NULL DEFAULT 1,
                    verification_status VARCHAR(30) NOT NULL DEFAULT 'unverified',
                    source_url VARCHAR(500),
                    last_verified VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_trauma_centers_name (name)
                )
            """)

            cls._prepare_prescription_tables(db)

            db.execute("""
                CREATE TABLE IF NOT EXISTS drug_interactions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    drug_a VARCHAR(150) NOT NULL,
                    drug_b VARCHAR(150) NOT NULL,
                    severity VARCHAR(20) NOT NULL DEFAULT 'moderate',
                    description VARCHAR(300) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_drug_interactions_pair (drug_a, drug_b)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS first_aid_guides (
                    guide_id INT AUTO_INCREMENT PRIMARY KEY,
                    slug VARCHAR(100) NOT NULL UNIQUE,
                    title VARCHAR(150) NOT NULL,
                    category VARCHAR(100) NOT NULL,
                    icon VARCHAR(50),
                    description TEXT,
                    introduction TEXT,
                    warning TEXT
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS first_aid_guide_items (
                    item_id INT AUTO_INCREMENT PRIMARY KEY,
                    guide_id INT NOT NULL,
                    item_type ENUM('step', 'avoid') NOT NULL,
                    item_order INT NOT NULL,
                    content TEXT NOT NULL,
                    CONSTRAINT fk_first_aid_items_guide FOREIGN KEY (guide_id)
                        REFERENCES first_aid_guides (guide_id)
                        ON DELETE CASCADE
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS vault_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    title VARCHAR(160) NOT NULL,
                    record_type VARCHAR(80) NOT NULL DEFAULT 'Medical report',
                    facility VARCHAR(160) DEFAULT NULL,
                    record_date DATE NOT NULL,
                    file_name VARCHAR(255) DEFAULT NULL,
                    file_mime VARCHAR(100) DEFAULT NULL,
                    file_data LONGBLOB DEFAULT NULL,
                    file_path VARCHAR(255) DEFAULT NULL,
                    ocr_status VARCHAR(20) NOT NULL DEFAULT 'stored',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_vault_records_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    UNIQUE KEY uq_vault_record (user_id, title, record_date),
                    KEY idx_vault_records_user_date (user_id, record_date)
                )
            """)

            cls._ensure_columns(
                db,
                "vault_records",
                {
                    "file_mime": "VARCHAR(100) DEFAULT NULL",
                    "file_data": "LONGBLOB DEFAULT NULL",
                },
            )
            db.execute(
                "ALTER TABLE vault_records MODIFY COLUMN ocr_status "
                "VARCHAR(20) NOT NULL DEFAULT 'stored'"
            )

            db.execute("""
                CREATE TABLE IF NOT EXISTS vault_audit_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    action VARCHAR(40) NOT NULL,
                    detail VARCHAR(500) DEFAULT NULL,
                    record_count INT NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_vault_audit_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    KEY idx_vault_audit_user (user_id, created_at)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS vault_share_links (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    recipient VARCHAR(160) NOT NULL,
                    scope VARCHAR(160) NOT NULL DEFAULT 'All vault records',
                    access_token VARCHAR(64) NOT NULL UNIQUE,
                    expires_at DATE NULL,
                    is_active TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_vault_share_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    KEY idx_vault_share_user (user_id, is_active)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS patient_health_profiles (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL UNIQUE,
                    blood_group VARCHAR(20) NULL,
                    allergies TEXT NULL,
                    medical_conditions TEXT NULL,
                    medications TEXT NULL,
                    emergency_contact_name VARCHAR(120) NULL,
                    emergency_contact_phone VARCHAR(30) NULL,
                    updated_at TIMESTAMP NULL DEFAULT NULL,
                    CONSTRAINT fk_health_profile_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE
                )
            """)

            cls._ensure_columns(
                db,
                "patient_health_profiles",
                {
                    "blood_group": "VARCHAR(20) NULL",
                    "allergies": "TEXT NULL",
                    "medical_conditions": "TEXT NULL",
                    "medications": "TEXT NULL",
                    "emergency_contact_name": "VARCHAR(120) NULL",
                    "emergency_contact_phone": "VARCHAR(30) NULL",
                    "updated_at": "TIMESTAMP NULL DEFAULT NULL",
                },
            )
            allergies_column = db.fetch_one(
                "SHOW COLUMNS FROM patient_health_profiles LIKE 'allergies'"
            )
            if allergies_column and "text" not in str(
                allergies_column.get("Type", "")
            ).lower():
                db.execute(
                    "ALTER TABLE patient_health_profiles "
                    "MODIFY COLUMN allergies TEXT NULL"
                )

            # Move emergency details saved before the shared health profile table existed.
            legacy_columns = {
                row["Field"] for row in db.fetch_all("SHOW COLUMNS FROM users")
            }
            legacy_emergency_columns = {
                "blood_group",
                "allergies",
                "medical_conditions",
                "medications",
                "emergency_contact_name",
                "emergency_contact_phone",
                "emergency_updated_at",
            }
            if legacy_emergency_columns <= legacy_columns:
                db.execute("""
                    INSERT INTO patient_health_profiles (
                        user_id, blood_group, allergies, medical_conditions,
                        medications, emergency_contact_name,
                        emergency_contact_phone, updated_at
                    )
                    SELECT
                        u.id,
                        COALESCE(u.blood_group, ''),
                        COALESCE(u.allergies, ''),
                        COALESCE(u.medical_conditions, ''),
                        COALESCE(u.medications, ''),
                        COALESCE(u.emergency_contact_name, ''),
                        COALESCE(u.emergency_contact_phone, ''),
                        u.emergency_updated_at
                    FROM users u
                    LEFT JOIN patient_health_profiles h ON h.user_id = u.id
                    WHERE h.id IS NULL
                      AND (
                        u.blood_group IS NOT NULL
                        OR u.allergies IS NOT NULL
                        OR u.medical_conditions IS NOT NULL
                        OR u.medications IS NOT NULL
                        OR u.emergency_contact_name IS NOT NULL
                        OR u.emergency_contact_phone IS NOT NULL
                        OR u.emergency_updated_at IS NOT NULL
                      )
                """)

            if cls._column_exists(db, "users", "allergies"):
                db.execute("""
                    UPDATE patient_health_profiles h
                    JOIN users u ON u.id = h.user_id
                    SET h.allergies = u.allergies
                    WHERE (h.allergies IS NULL OR h.allergies = '')
                      AND u.allergies IS NOT NULL
                      AND u.allergies != ''
                """)
                db.execute("""
                    INSERT INTO patient_health_profiles (user_id, allergies)
                    SELECT u.id, u.allergies
                    FROM users u
                    LEFT JOIN patient_health_profiles h ON h.user_id = u.id
                    WHERE h.id IS NULL
                      AND u.allergies IS NOT NULL
                      AND u.allergies != ''
                """)
                cls._drop_column_if_exists(db, "users", "allergies")

            db.execute("""
                CREATE TABLE IF NOT EXISTS health_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    record_type VARCHAR(20) NOT NULL,
                    title VARCHAR(150) NOT NULL,
                    description TEXT NOT NULL,
                    provider VARCHAR(150) NOT NULL DEFAULT '',
                    record_date DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_health_history_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    KEY idx_health_history_user_date (user_id, record_date)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS conflict_overrides (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    practitioner_id INT NOT NULL,
                    practitioner_role VARCHAR(20) NOT NULL DEFAULT '',
                    medicines TEXT NOT NULL,
                    alerts TEXT NOT NULL,
                    justification VARCHAR(500) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_conflict_overrides_user FOREIGN KEY (user_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    CONSTRAINT fk_conflict_overrides_practitioner FOREIGN KEY (practitioner_id)
                        REFERENCES users (id) ON DELETE CASCADE,
                    KEY idx_conflict_overrides_user (user_id, created_at)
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

            cls._ensure_unique_key(
                db, "trauma_centers", "uq_trauma_centers_name", "name"
            )
            cls._ensure_columns(db, "trauma_centers", TRAUMA_CENTER_EXTRA_COLUMNS)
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

    @staticmethod
    def _drop_column_if_exists(db, table, column):
        if Database._column_exists(db, table, column):
            db.execute(f"ALTER TABLE {table} DROP COLUMN {column}")

    @staticmethod
    def _ensure_foreign_key(db, table, constraint_name, definition):
        existing = db.fetch_one(
            "SELECT COUNT(*) AS total FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = %s "
            "AND CONSTRAINT_NAME = %s AND CONSTRAINT_TYPE = 'FOREIGN KEY'",
            (table, constraint_name),
        )["total"]
        if not existing:
            db.execute(
                f"ALTER TABLE {table} ADD CONSTRAINT {constraint_name} {definition}"
            )

    @classmethod
    def _normalize_doctor_specialties(cls, db):
        """Move doctor specialty strings into the lookup and join tables."""
        has_doctor_specialty = cls._column_exists(db, "doctors", "specialty")
        has_tag_column = cls._column_exists(db, "doctor_specialties", "tag_name")
        if not has_doctor_specialty and not has_tag_column:
            return

        name_column = db.fetch_one("SHOW COLUMNS FROM specialties LIKE 'name'")
        if name_column and "varchar(160)" not in str(
            name_column.get("Type", "")
        ).lower():
            db.execute(
                "ALTER TABLE specialties MODIFY COLUMN name VARCHAR(160) NOT NULL"
            )

        if has_doctor_specialty:
            db.execute(
                "INSERT IGNORE INTO specialties (name) "
                "SELECT DISTINCT TRIM(specialty) FROM doctors "
                "WHERE specialty IS NOT NULL AND TRIM(specialty) <> ''"
            )
        if has_tag_column:
            db.execute(
                "INSERT IGNORE INTO specialties (name) "
                "SELECT DISTINCT TRIM(tag_name) FROM doctor_specialties "
                "WHERE tag_name IS NOT NULL AND TRIM(tag_name) <> ''"
            )

        cls._ensure_columns(db, "doctor_specialties", {"specialty_id": "INT NULL"})

        if has_tag_column:
            db.execute("""
                UPDATE doctor_specialties ds
                JOIN specialties s ON s.name = TRIM(ds.tag_name)
                SET ds.specialty_id = s.id
                WHERE ds.specialty_id IS NULL
                  AND ds.tag_name IS NOT NULL
                  AND TRIM(ds.tag_name) <> ''
            """)

        if has_doctor_specialty:
            db.execute("""
                INSERT INTO doctor_specialties (doctor_id, specialty_id)
                SELECT d.id, s.id
                FROM doctors d
                JOIN specialties s ON s.name = TRIM(d.specialty)
                LEFT JOIN doctor_specialties ds
                  ON ds.doctor_id = d.id AND ds.specialty_id = s.id
                WHERE ds.id IS NULL
                  AND d.specialty IS NOT NULL
                  AND TRIM(d.specialty) <> ''
            """)

        db.execute("DELETE FROM doctor_specialties WHERE specialty_id IS NULL")
        db.execute("""
            DELETE ds
            FROM doctor_specialties ds
            JOIN doctor_specialties keep
              ON keep.doctor_id = ds.doctor_id
             AND keep.specialty_id = ds.specialty_id
             AND keep.id < ds.id
        """)
        db.execute(
            "ALTER TABLE doctor_specialties MODIFY COLUMN specialty_id INT NOT NULL"
        )
        cls._ensure_unique_key(
            db, "doctor_specialties", "uq_doctor_specialty", "doctor_id, specialty_id"
        )
        cls._ensure_foreign_key(
            db,
            "doctor_specialties",
            "fk_doctor_specialties_specialty",
            "FOREIGN KEY (specialty_id) REFERENCES specialties (id) ON DELETE CASCADE",
        )
        if has_tag_column:
            cls._drop_column_if_exists(db, "doctor_specialties", "tag_name")
        if has_doctor_specialty:
            cls._drop_column_if_exists(db, "doctors", "specialty")

    @staticmethod
    def _json_list(value):
        if value is None or value == "":
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, (bytes, bytearray)):
            value = value.decode("utf-8", errors="replace")
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except (TypeError, ValueError):
                return []
        else:
            parsed = value
        return parsed if isinstance(parsed, list) else []

    @staticmethod
    def _has_hospital_details(db, table, hospital_id):
        return bool(
            db.fetch_one(
                f"SELECT COUNT(*) AS total FROM {table} WHERE hospital_id = %s",
                (hospital_id,),
            )["total"]
        )

    @classmethod
    def _copy_hospital_details(cls, db, row, legacy_columns):
        hospital_id = row["id"]

        if "services" in legacy_columns and not cls._has_hospital_details(
            db, "hospital_services", hospital_id
        ):
            for order, item in enumerate(
                cls._json_list(row.get("services")), start=1
            ):
                name = item.get("name") if isinstance(item, dict) else item
                name = str(name or "").strip()[:200]
                if name:
                    db.execute(
                        "INSERT INTO hospital_services "
                        "(hospital_id, item_order, name) VALUES (%s, %s, %s)",
                        (hospital_id, order, name),
                    )

        if "departments" in legacy_columns and not cls._has_hospital_details(
            db, "hospital_departments", hospital_id
        ):
            for order, item in enumerate(
                cls._json_list(row.get("departments")), start=1
            ):
                if isinstance(item, dict):
                    name = item.get("name")
                    tags = item.get("tags") or ""
                    doctor = item.get("doctor") or ""
                    role = item.get("role") or ""
                else:
                    name, tags, doctor, role = item, "", "", ""
                if isinstance(tags, (list, tuple)):
                    tags = ", ".join(str(tag) for tag in tags if tag)
                name = str(name or "").strip()[:200]
                if name:
                    db.execute(
                        "INSERT INTO hospital_departments "
                        "(hospital_id, item_order, name, tags, doctor, role) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (
                            hospital_id,
                            order,
                            name,
                            str(tags).strip()[:255],
                            str(doctor).strip()[:160],
                            str(role).strip()[:160],
                        ),
                    )

        if "facilities" in legacy_columns and not cls._has_hospital_details(
            db, "hospital_facilities", hospital_id
        ):
            for order, item in enumerate(
                cls._json_list(row.get("facilities")), start=1
            ):
                if isinstance(item, dict):
                    name = item.get("name")
                    description = item.get("desc") or item.get("description") or ""
                else:
                    name, description = item, ""
                name = str(name or "").strip()[:200]
                if name:
                    db.execute(
                        "INSERT INTO hospital_facilities "
                        "(hospital_id, item_order, name, description) "
                        "VALUES (%s, %s, %s, %s)",
                        (
                            hospital_id,
                            order,
                            name,
                            str(description).strip()[:500],
                        ),
                    )

    @classmethod
    def _normalize_hospital_details(cls, db):
        """Move hospital services, departments and facilities JSON into child tables."""
        legacy_columns = [
            column
            for column in ("services", "departments", "facilities")
            if cls._column_exists(db, "hospitals", column)
        ]
        if not legacy_columns:
            return

        selected = ", ".join(["id", *legacy_columns])
        with db.transaction():
            for row in db.fetch_all(f"SELECT {selected} FROM hospitals ORDER BY id"):
                cls._copy_hospital_details(db, row, legacy_columns)

        for column in legacy_columns:
            cls._drop_column_if_exists(db, "hospitals", column)

    @classmethod
    def _prepare_prescription_tables(cls, db):
        """Create the prescription tables, migrating the flat one-row-per-medicine table."""
        legacy_rows = None

        if cls._table_exists(db, "prescriptions_flat_legacy"):
            raise RuntimeError(
                "The table 'prescriptions_flat_legacy' still exists, so an earlier "
                "migration stopped half way. Check that table, drop it, then run this again."
            )

        if cls._table_exists(db, "prescriptions"):
            if cls._column_exists(db, "prescriptions", "medicine_name"):
                legacy_rows = db.fetch_all(
                    "SELECT user_id, medicine_name, dosage, frequency, instructions, "
                    "prescribed_by, prescribed_date, status, created_at "
                    "FROM prescriptions ORDER BY id"
                )
                db.execute("RENAME TABLE prescriptions TO prescriptions_flat_legacy")
                for constraint in db.fetch_all(
                    "SELECT CONSTRAINT_NAME AS name FROM information_schema.TABLE_CONSTRAINTS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
                    "AND CONSTRAINT_TYPE = 'FOREIGN KEY'",
                    ("prescriptions_flat_legacy",),
                ):
                    name = constraint["name"].replace("`", "``")
                    db.execute(
                        f"ALTER TABLE prescriptions_flat_legacy DROP FOREIGN KEY `{name}`"
                    )
            elif not cls._column_exists(db, "prescriptions", "doctor_name"):
                raise RuntimeError(
                    "The 'prescriptions' table already exists in an unrecognised shape. "
                    "Drop it (this deletes its rows) or migrate it to the MediLink schema, "
                    "then run this again."
                )

        for statement in PRESCRIPTION_TABLES_SQL:
            db.execute(statement)

        if legacy_rows is not None:
            cls._copy_flat_prescriptions(db, legacy_rows)

    @classmethod
    def _copy_flat_prescriptions(cls, db, legacy_rows):
        """Move one-row-per-medicine records into a prescription with its medicines."""
        before = db.fetch_one(
            "SELECT COUNT(*) AS total FROM prescription_medicines"
        )["total"]

        groups = {}
        for row in legacy_rows:
            key = (row["user_id"], row["prescribed_by"] or "", row["prescribed_date"])
            groups.setdefault(key, []).append(row)

        for (user_id, doctor_name, prescription_date), rows in groups.items():
            status = "active" if any(r["status"] == "active" for r in rows) else "inactive"
            prescription_id = db.execute(
                "INSERT INTO prescriptions "
                "(user_id, doctor_name, hospital_name, prescription_date, status, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    doctor_name,
                    "",
                    prescription_date,
                    status,
                    rows[0]["created_at"],
                ),
            )
            for row in rows:
                db.execute(
                    "INSERT INTO prescription_medicines "
                    "(prescription_id, medicine_name, dosage, frequency, duration, instructions) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        prescription_id,
                        row["medicine_name"],
                        row["dosage"],
                        row["frequency"],
                        "",
                        row["instructions"],
                    ),
                )

        after = db.fetch_one(
            "SELECT COUNT(*) AS total FROM prescription_medicines"
        )["total"]

        if after - before != len(legacy_rows):
            raise RuntimeError(
                f"Copied {after - before} of {len(legacy_rows)} medicines, so the old rows "
                "were kept in 'prescriptions_flat_legacy'. Check that table, then run this again."
            )

        db.execute("DROP TABLE prescriptions_flat_legacy")

    @staticmethod
    def _seed_hospitals(db):
        db.execute(
            "DELETE FROM hospitals "
            "WHERE name IN (%s, %s, %s) AND phone IN (%s, %s, %s)",
            (
                "City General Hospital",
                "Kathmandu Trauma Center",
                "Lalitpur Community Hospital",
                "+977 1-555-0100",
                "+977 1-555-0200",
                "+977 1-555-0300",
            ),
        )
        hospitals = (
            {
                'name': 'Seven To Seven Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Sinamangal, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4494208',
                'specialty': 'Prescription medicines & online delivery',
                'latitude': 27.7006168,
                'longitude': 85.3425989,
                'hours_badge': 'Open daily, 7:00 AM - 7:00 PM',
            },
            {
                'name': 'RaDiance Pharmacy & Clinic',
                'facility_type': 'pharmacy',
                'address': 'Tinkune, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9806695353',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6897122,
                'longitude': 85.3427646,
                'hours_badge': 'Open daily, 9:00 AM - 9:00 PM',
            },
            {
                'name': 'Medigreen Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Battisputali, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9860136936',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6964822,
                'longitude': 85.346313,
                'hours_badge': 'Open daily, 8:00 AM - 9:00 PM',
            },
            {
                'name': 'Ecolife Pharma',
                'facility_type': 'pharmacy',
                'address': 'Koteshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9848861295',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6854472,
                'longitude': 85.3447098,
                'hours_badge': 'Open daily, 6:00 AM - 10:00 PM',
            },
            {
                'name': 'Life Style Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Lazimpat, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9851058502',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.723039,
                'longitude': 85.321198,
                'hours_badge': 'Open daily, 7:30 AM - 8:30 PM',
            },
            {
                'name': 'Ganga Medical Store',
                'facility_type': 'pharmacy',
                'address': 'Dharma Path, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4244258',
                'specialty': 'Prescription medicines & medical equipment',
                'latitude': 27.702923,
                'longitude': 85.308855,
                'hours_badge': 'Sun-Fri, 8:00 AM - 10:00 PM',
            },
            {
                'name': 'Nilam Aushadhi Ghar',
                'facility_type': 'pharmacy',
                'address': 'Tripureshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4260726',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6935416,
                'longitude': 85.3139371,
                'hours_badge': 'Open daily, 10:00 AM - 7:00 PM',
            },
            {
                'name': 'Boudhanath Medico Pharma',
                'facility_type': 'pharmacy',
                'address': 'Boudha, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4914555',
                'specialty': 'Prescription medicines & specialty drugs',
                'latitude': 27.7207372,
                'longitude': 85.3621225,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Saski Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Chabahil, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9848200383',
                'specialty': 'Prescription medicines, baby & skin care',
                'latitude': 27.7183835,
                'longitude': 85.3496424,
                'hours_badge': 'Open daily, 7:30 AM - 9:30 PM',
            },
            {
                'name': 'Siddhartha Pharmacia and Cosmetic Mart',
                'facility_type': 'pharmacy',
                'address': 'New Baneshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-5912261',
                'specialty': 'Prescription medicines & dermatology care',
                'latitude': 27.6877632,
                'longitude': 85.3354774,
                'hours_badge': 'Sun-Fri, 8:00 AM - 8:30 PM; Sat, 10:30 AM - 8:30 PM',
            },
            {
                'name': 'Wangla Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Gongabu, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9867759135',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.7320052,
                'longitude': 85.3097844,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Gorkha Manaslu Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Sorakhutte, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4985194',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.7193275,
                'longitude': 85.3042164,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Chamati Wasa Pasa',
                'facility_type': 'pharmacy',
                'address': 'Chamati, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4362473',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.7179012,
                'longitude': 85.2985261,
                'hours_badge': 'Open daily, 8:00 AM - 9:00 PM',
            },
            {
                'name': 'Versatile Pharmacia Pvt. Ltd.',
                'facility_type': 'pharmacy',
                'address': 'Dhungedhara, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9714624268',
                'specialty': 'Prescription medicines, vaccines & derma care',
                'latitude': 27.7228733,
                'longitude': 85.2884557,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Subastha Pharma',
                'facility_type': 'pharmacy',
                'address': 'Budhanilkantha, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 01-4373143',
                'specialty': '24/7 prescription pharmacy',
                'latitude': 27.732221,
                'longitude': 85.3449249,
                'hours_badge': 'Open 24 hours',
            },
            {
                'name': 'Sammriddhi Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Siddhapokhari, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9746513464',
                'specialty': '24/7 prescription pharmacy',
                'latitude': 27.6716727,
                'longitude': 85.4220177,
                'hours_badge': 'Open 24 hours',
            },
            {
                'name': 'Doleshwor Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Siddhapokhari, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9843598350',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.671696,
                'longitude': 85.422078,
                'hours_badge': 'Sun-Fri, 7:00 AM - 9:30 PM; Sat, 7:00 AM - 9:15 PM',
            },
            {
                'name': 'Subharambha Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Anantalingeshwar, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9766462410',
                'specialty': 'Community prescription pharmacy',
                'latitude': 27.6711875,
                'longitude': 85.3828125,
                'hours_badge': 'Sun-Fri, 7:00 AM - 9:00 PM; Sat, 8:00 AM - 9:00 PM',
            },
            {
                'name': 'Yatu Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Kamalbinayak, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9849127296',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.677392,
                'longitude': 85.4369141,
                'hours_badge': 'Open daily, 7:00 AM - 10:00 PM',
            },
            {
                'name': 'Himal Pharmacy and Clinic',
                'facility_type': 'pharmacy',
                'address': 'Suryabinayak, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9814222858',
                'specialty': '24/7 prescription pharmacy',
                'latitude': 27.6684437,
                'longitude': 85.4053474,
                'hours_badge': 'Open 24 hours',
            },
            {
                'name': 'Vista Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Kaushaltar, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9862549448',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.670196,
                'longitude': 85.365234,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Kastuv Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Duwakot, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9810241691',
                'specialty': '24/7 prescription pharmacy',
                'latitude': 27.7009282,
                'longitude': 85.4160012,
                'hours_badge': 'Open 24 hours Mon-Sat; Sun, 7:15 AM - 12:00 AM',
            },
            {
                'name': 'Bhaktapur Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Tripurasundari, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 01-6613388',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6728707,
                'longitude': 85.4299399,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Shuvashree Medico Pharma',
                'facility_type': 'pharmacy',
                'address': 'Gatthaghar, Madhyapur Thimi, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 01-6630031',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6744626,
                'longitude': 85.3741913,
                'hours_badge': 'Sun-Fri, 10:00 AM - 8:30 PM; Sat, 9:45 AM - 8:30 PM',
            },
            {
                'name': 'Jiwanta Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Sallaghari, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 01-6615164',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6714716,
                'longitude': 85.4239454,
                'hours_badge': 'Open daily, 7:00 AM - 7:00 PM',
            },
            {
                'name': 'CAN Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Jagati-Kamalbinayak Rd, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9841849701',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.671771,
                'longitude': 85.4380469,
                'hours_badge': 'Open daily, 8:00 AM - 7:00 PM',
            },
            {
                'name': 'Suryabinayak Medical Store',
                'facility_type': 'pharmacy',
                'address': 'Suryabinayak, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9841206273',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.664886,
                'longitude': 85.425486,
                'hours_badge': 'Open daily, 7:00 AM - 8:00 PM',
            },
            {
                'name': 'Shanti Pharma',
                'facility_type': 'pharmacy',
                'address': 'Pulchowk, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5446777',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6768774,
                'longitude': 85.3160778,
                'hours_badge': 'Open daily, 8:00 AM - 9:00 PM',
            },
            {
                'name': 'Gautam Pharmacy and Diagnostic Center',
                'facility_type': 'pharmacy',
                'address': 'Pulchowk, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9851176445',
                'specialty': 'Prescription medicines & diagnostic support',
                'latitude': 27.6759187,
                'longitude': 85.3144347,
                'hours_badge': 'Open daily, 7:00 AM - 10:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Jawalakhel Branch',
                'facility_type': 'pharmacy',
                'address': 'Jawalakhel, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9703052957',
                'specialty': 'Prescription medicines & specialty drugs',
                'latitude': 27.6749267,
                'longitude': 85.3147686,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': "Napin's Pharma",
                'facility_type': 'pharmacy',
                'address': 'Jawalakhel, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5552352',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6743109,
                'longitude': 85.3154815,
                'hours_badge': 'Sun & Tue-Fri, 8:00 AM - 6:00 PM; closed Mon & Sat',
            },
            {
                'name': 'Sunaulo Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Pulchowk, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9841190364',
                'specialty': 'Community prescription pharmacy',
                'latitude': 27.6768759,
                'longitude': 85.3191795,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Medisuite Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Lukusi, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9766898312',
                'specialty': 'Prescription medicines & skin care',
                'latitude': 27.6670645,
                'longitude': 85.3287546,
                'hours_badge': 'Sun, Tue-Fri 7:00 AM - 9:00 PM; Mon 7:30 AM - 9:00 PM; Sat 7:30 AM - 8:30 PM',
            },
            {
                'name': 'Janasewa Pharma',
                'facility_type': 'pharmacy',
                'address': 'Patan, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5532209',
                'specialty': 'Prescription medicines & home delivery',
                'latitude': 27.6692748,
                'longitude': 85.3286251,
                'hours_badge': 'Open daily, 7:30 AM - 11:00 AM & 4:00 PM - 8:30 PM',
            },
            {
                'name': 'Dhapakhel Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Dhapakhel, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5573681',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6284218,
                'longitude': 85.3278942,
                'hours_badge': 'Open daily, 7:15 AM - 8:00 PM',
            },
            {
                'name': 'Nirvana Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Patan, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5433000',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6757954,
                'longitude': 85.3145728,
                'hours_badge': 'Open daily, 6:00 AM - 11:00 PM',
            },
            {
                'name': 'Sundhara Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Sundhara, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9768894543',
                'specialty': 'Prescription medicines & health checks',
                'latitude': 27.6694605,
                'longitude': 85.3282635,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Shubhaprabhat Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Kanibahal, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9843876724',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.6672456,
                'longitude': 85.3278344,
                'hours_badge': 'Open daily, 7:00 AM - 8:45 PM',
            },
            {
                'name': 'Kopundole Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Kupondole, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5524019',
                'specialty': 'Prescription medicines & medical supplies',
                'latitude': 27.6867779,
                'longitude': 85.31741,
                'hours_badge': 'Sun-Fri, 8:00 AM - 10:00 PM',
            },
            {
                'name': 'Imadol Pharmacy',
                'facility_type': 'pharmacy',
                'address': 'Imadol, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9860970172',
                'specialty': 'Prescription medicines & wellness products',
                'latitude': 27.6621625,
                'longitude': 85.3414531,
                'hours_badge': 'Open daily, 6:00 AM - 10:00 PM',
            },
            {
                'name': 'Shyam Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Dhaugal, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5533461',
                'specialty': 'Prescription medicines & medical supplies',
                'latitude': 27.6736449,
                'longitude': 85.3235532,
                'hours_badge': 'Open daily, 7:00 AM - 9:00 PM',
            },
            {
                'name': 'Teen Medical Hall',
                'facility_type': 'pharmacy',
                'address': 'Lagankhel, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 01-5539840',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.664425,
                'longitude': 85.3299059,
                'hours_badge': 'Sun-Fri, 7:00 AM - 10:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Bhagwatibahal Branch',
                'facility_type': 'pharmacy',
                'address': 'Thirbam Sadak, Naxal, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.7124125,
                'longitude': 85.3285781,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Budhanilkantha Branch',
                'facility_type': 'pharmacy',
                'address': 'Golphutar Main Sadak, Budhanilkantha, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.76075,
                'longitude': 85.351968,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Dhumbarahi Branch',
                'facility_type': 'pharmacy',
                'address': 'Madi Marg, Dhumbarahi, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.724424,
                'longitude': 85.34005,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Gyaneshwor Branch',
                'facility_type': 'pharmacy',
                'address': 'Pashupati Marg, Gyaneshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9764550517',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.709582,
                'longitude': 85.328261,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Imadol Branch',
                'facility_type': 'pharmacy',
                'address': 'Imadol, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9766884357',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.656554,
                'longitude': 85.3486692,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Jhamsikhel Branch',
                'facility_type': 'pharmacy',
                'address': 'Jhamsikhel, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9766495031',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.678426,
                'longitude': 85.309578,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Khusibu Branch',
                'facility_type': 'pharmacy',
                'address': 'Swayambhu Marg, Khusibu, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9745618097',
                'specialty': 'Prescription medicines & daily essentials',
                'latitude': 27.717673,
                'longitude': 85.305666,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Kuleshwor Branch',
                'facility_type': 'pharmacy',
                'address': 'Chunne Bhairab Marg, Kuleshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9766884356',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6941187,
                'longitude': 85.2986388,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Maitidevi Branch',
                'facility_type': 'pharmacy',
                'address': 'Maitidevi Marg, Maitidevi, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9805614133',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.707046,
                'longitude': 85.3333667,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Mid Baneshwor Branch',
                'facility_type': 'pharmacy',
                'address': 'Pipal Bot Marg, Mid Baneshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9703709558',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.6996353,
                'longitude': 85.3383828,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Old Baneshwor Branch',
                'facility_type': 'pharmacy',
                'address': 'Old Baneshwor, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.7020916,
                'longitude': 85.3389686,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Ratopul Branch',
                'facility_type': 'pharmacy',
                'address': 'Pashupati Road, Ratopul, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.708197,
                'longitude': 85.339037,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Sallaghari Branch',
                'facility_type': 'pharmacy',
                'address': 'Sallaghari, Bhaktapur',
                'city': 'Bhaktapur',
                'phone': '+977 9851416640',
                'specialty': 'Prescription medicines & health care',
                'latitude': 27.6707464,
                'longitude': 85.4100106,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Satdobato Branch',
                'facility_type': 'pharmacy',
                'address': 'Satdobato, Lalitpur',
                'city': 'Lalitpur',
                'phone': '+977 9761703282',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.657631,
                'longitude': 85.322903,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Sitapaila Branch',
                'facility_type': 'pharmacy',
                'address': 'Sitapaila Marg, Sitapaila, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9713747046',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.7139201,
                'longitude': 85.2736785,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
            {
                'name': 'Norvic Pharmacia Tahachal Branch',
                'facility_type': 'pharmacy',
                'address': 'Tahachal Marg, Tahachal, Kathmandu',
                'city': 'Kathmandu',
                'phone': '+977 9714584152',
                'specialty': 'Prescription medicines & health supplies',
                'latitude': 27.7015145,
                'longitude': 85.2990129,
                'hours_badge': 'Open daily, 6:00 AM - 9:00 PM',
            },
        )

        columns = (
            "name",
            "facility_type",
            "address",
            "phone",
            "emergency_phone",
            "overview",
            "city",
            "latitude",
            "longitude",
            "hours_badge",
            "specialty",
            "opd_hours",
            "er_hours",
            "entrance",
            "tags",
        )
        for hospital in hospitals:
            db.execute(
                f"""
                INSERT IGNORE INTO hospitals ({", ".join(columns)})
                VALUES ({", ".join(["%s"] * len(columns))})
                """,
                tuple(hospital.get(column) for column in columns),
            )


close_request_connection = Database.close_request_connection

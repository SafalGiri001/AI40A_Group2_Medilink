import json
from contextlib import contextmanager

import pymysql
from flask import g, has_app_context
from werkzeug.security import generate_password_hash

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
        ("drug_interactions", "drug_a"),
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
                    date_of_birth DATE NULL,
                    phone VARCHAR(20) NULL,
                    address VARCHAR(255) NULL,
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
                },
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
                    services JSON NULL,
                    departments JSON NULL,
                    facilities JSON NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cls._ensure_columns(
                db,
                "hospitals",
                {"specialty": "VARCHAR(255) DEFAULT NULL"},
            )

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
        hospitals = (
            {
                "name": "City General Hospital",
                "facility_type": "hospital",
                "address": "Baneshwor, Kathmandu",
                "phone": "+977 1-555-0100",
                "emergency_phone": "+977 1-555-0911",
                "overview": "A multidisciplinary hospital providing emergency, outpatient, diagnostic, and inpatient care.",
                "city": "Kathmandu",
                "latitude": 27.6942,
                "longitude": 85.3373,
                "hours_badge": "Open 24 hours",
                "opd_hours": "Sunday-Friday, 8:00 AM-8:00 PM",
                "er_hours": "Open 24 hours",
                "entrance": "Emergency entrance on the east side.",
                "tags": "Emergency · Trauma · ICU",
                "services": ["Emergency & trauma", "ICU", "Diagnostic imaging", "Pharmacy"],
                "departments": [
                    {
                        "name": "Emergency & Trauma",
                        "tags": "24/7 triage · Acute care",
                        "doctor": "Duty Medical Officer",
                        "role": "Emergency Department",
                    },
                    {
                        "name": "General Medicine",
                        "tags": "Outpatient · Consultations",
                        "doctor": "Attending Physician",
                        "role": "Internal Medicine",
                    },
                ],
                "facilities": [
                    {"name": "24/7 Emergency", "desc": "Rapid triage and urgent stabilization"},
                    {"name": "Diagnostic Lab & Imaging", "desc": "On-site blood work and scans"},
                    {"name": "Pharmacy", "desc": "Prescription medications available"},
                ],
            },
            {
                "name": "Kathmandu Trauma Center",
                "facility_type": "hospital",
                "address": "Kalanki, Kathmandu",
                "phone": "+977 1-555-0200",
                "emergency_phone": "+977 1-555-0922",
                "overview": "A specialist trauma center with rapid surgical and critical-care support.",
                "city": "Kathmandu",
                "latitude": 27.6938,
                "longitude": 85.2807,
                "hours_badge": "Open 24 hours",
                "opd_hours": "Sunday-Friday, 9:00 AM-5:00 PM",
                "er_hours": "Open 24 hours",
                "entrance": "Ambulance bay at the main entrance.",
                "tags": "Trauma · Surgery · Ambulance",
                "services": ["Trauma surgery", "Ambulance", "Critical care", "Radiology"],
                "departments": [
                    {
                        "name": "Trauma Surgery",
                        "tags": "Emergency surgery · Orthopedics",
                        "doctor": "Trauma Surgeon",
                        "role": "Trauma Department",
                    }
                ],
                "facilities": [
                    {"name": "Ambulance Bay", "desc": "Direct emergency ambulance access"},
                    {"name": "Operating Theatres", "desc": "Emergency surgical suites"},
                ],
            },
            {
                "name": "Lalitpur Community Hospital",
                "facility_type": "hospital",
                "address": "Patan, Lalitpur",
                "phone": "+977 1-555-0300",
                "emergency_phone": "+977 1-555-0933",
                "overview": "Community-focused acute care with outpatient and pediatric services.",
                "city": "Lalitpur",
                "latitude": 27.6710,
                "longitude": 85.3240,
                "hours_badge": "Emergency open 24 hours",
                "opd_hours": "Sunday-Friday, 8:00 AM-6:00 PM",
                "er_hours": "Open 24 hours",
                "entrance": "Emergency entrance beside the parking area.",
                "tags": "Emergency · Pediatrics · Pharmacy",
                "services": ["Emergency care", "Pediatrics", "Laboratory", "Pharmacy"],
                "departments": [
                    {
                        "name": "Pediatrics",
                        "tags": "Children's care · Acute visits",
                        "doctor": "Pediatrician",
                        "role": "Pediatrics Department",
                    }
                ],
                "facilities": [
                    {"name": "Emergency Care", "desc": "Urgent assessment and stabilization"},
                    {"name": "Pediatric Clinic", "desc": "Care for infants and children"},
                ],
            },
            {
                "name": "CareWell 24/7 Pharmacy",
                "facility_type": "pharmacy",
                "address": "Kupondole, Lalitpur",
                "city": "Lalitpur",
                "phone": "+977 1-554-1120",
                "specialty": "Prescription medicines & essentials",
                "latitude": 27.6845,
                "longitude": 85.3162,
                "hours_badge": "Open daily, 6:00 AM - 11:00 PM",
            },
            {
                "name": "HealthPlus Pharmacy",
                "facility_type": "pharmacy",
                "address": "New Baneshwor, Kathmandu",
                "city": "Kathmandu",
                "phone": "+977 1-478-1290",
                "specialty": "Prescription medicines & daily essentials",
                "latitude": 27.6893,
                "longitude": 85.3398,
                "hours_badge": "Open daily, 7:00 AM - 10:00 PM",
            },
            {
                "name": "Sagarmatha Pharmacy",
                "facility_type": "pharmacy",
                "address": "Jhamsikhel, Lalitpur",
                "city": "Lalitpur",
                "phone": "+977 1-555-0231",
                "specialty": "Prescription medicines & health supplies",
                "latitude": 27.6764,
                "longitude": 85.3090,
                "hours_badge": "Open daily, 8:00 AM - 9:00 PM",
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
            "services",
            "departments",
            "facilities",
        )
        for hospital in hospitals:
            db.execute(
                f"""
                INSERT IGNORE INTO hospitals ({", ".join(columns)})
                VALUES ({", ".join(["%s"] * len(columns))})
                """,
                tuple(
                    json.dumps(hospital.get(column))
                    if isinstance(hospital.get(column), (list, dict))
                    else hospital.get(column)
                    for column in columns
                ),
            )

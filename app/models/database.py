import json

import pymysql
from werkzeug.security import generate_password_hash

import config


SAMPLE_DOCTORS = (
    ("Dr. Aarav Shrestha", "Cardiology", "MBBS, MD Cardiology", "Norvic International Hospital", 14, 1200),
    ("Dr. Binita Gurung", "Dermatology", "MBBS, MD Dermatology", "Grande International Hospital", 9, 800),
    ("Dr. Chirag Thapa", "Orthopaedics", "MBBS, MS Orthopaedics", "B&B Hospital", 11, 900),
    ("Dr. Deepika Rai", "Paediatrics", "MBBS, MD Paediatrics", "Patan Academy of Health Sciences", 7, 700),
    ("Dr. Eshan Maharjan", "Neurology", "MBBS, DM Neurology", "Teaching Hospital, Maharajgunj", 16, 1500),
    ("Dr. Fabiola Shrestha", "General Medicine", "MBBS, MD Internal Medicine", "Civil Service Hospital", 5, 600),
)

SAMPLE_TRAUMA_CENTERS = (
    ("National Trauma Center", "Mahankal, Kathmandu 44600", 27.705600, 85.315600, "+977-1-4219608", "Level I", 1),
    ("Kirtipur Hospital Trauma Unit", "Kirtipur, Kathmandu 44600", 27.679500, 85.279000, "+977-1-4331030", "Level II", 1),
)

class Database:
    """Handles all MySQL work for the app."""

    def __init__(self):
        """Open a database connection when the object is created."""
        self.__connection = self.__connect()

    @staticmethod
    def __connect(include_database=True):
        """Open a connection, optionally without selecting a database."""
        options = {
            "host": config.MYSQL_HOST,
            "user": config.MYSQL_USER,
            "password": config.MYSQL_PASSWORD,
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
        }
        if include_database:
            options["database"] = config.MYSQL_DATABASE
        return pymysql.connect(**options)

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
            self.__connection.commit()
            return last_id
        except Exception:
            self.__connection.rollback()
            raise

    def close(self):
        """Close the database connection."""
        self.__connection.close()

    @classmethod
    def create_tables(cls):
        """Create the database and tables if they do not exist yet."""
        cls.__create_database()

        db = cls()
        try:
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
                    name VARCHAR(120) NOT NULL,
                    specialty VARCHAR(80) NOT NULL,
                    qualification VARCHAR(160) NOT NULL,
                    hospital VARCHAR(160) NOT NULL,
                    experience_years INT NOT NULL DEFAULT 0,
                    consultation_fee INT NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            if not db.fetch_one("SELECT id FROM doctors LIMIT 1"):
                for doctor in SAMPLE_DOCTORS:
                    db.execute(
                        "INSERT INTO doctors (name, specialty, qualification, hospital, experience_years, consultation_fee) VALUES (%s, %s, %s, %s, %s, %s)",
                        doctor,
                    )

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
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            if not db.fetch_one("SELECT id FROM trauma_centers LIMIT 1"):
                for center in SAMPLE_TRAUMA_CENTERS:
                    db.execute(
                        "INSERT INTO trauma_centers "
                        "(name, address, latitude, longitude, phone, trauma_level, emergency_24_7) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        center,
                    )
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

    @classmethod
    def __create_database(cls):
        """Connect to the server and create the app database if it is missing."""
        database = config.MYSQL_DATABASE.replace("`", "``")
        connection = cls.__connect(include_database=False)
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
            connection.commit()
        finally:
            connection.close()

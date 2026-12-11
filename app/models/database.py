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

# US14 / US16 — facilities shown on the interactive map. Hospitals and
# pharmacies live in one table (type column); trauma centers keep their own
# table so the trauma-center API and the map share one source.
SAMPLE_HOSPITALS = (
    (
        "Norvic International Hospital",
        "hospital",
        "Thapathali, Kathmandu 44600",
        "Kathmandu",
        "+977-1-5970032",
        "Multi-specialty, Emergency & Cardiology",
        "Open 24 Hours",
        27.690400,
        85.319600,
    ),
    (
        "Patan Hospital",
        "hospital",
        "Lagankhel, Lalitpur 44700",
        "Lalitpur",
        "+977-1-5522266",
        "General Medicine, Surgery & OPD",
        "Open 24 Hours",
        27.668100,
        85.320600,
    ),
    (
        "CareWell 24/7 Pharmacy",
        "pharmacy",
        "Kupondole, Lalitpur 44600",
        "Lalitpur",
        "+977-1-5541120",
        "Prescription Medicines & Essentials",
        "Open Daily · 6:00 AM – 11:00 PM",
        27.684500,
        85.316200,
    ),
    (
        "HealthPlus Pharmacy",
        "pharmacy",
        "New Baneshwor, Kathmandu 44600",
        "Kathmandu",
        "+977-1-4781290",
        "Prescription Medicines & Daily Essentials",
        "Open Daily · 7:00 AM – 10:00 PM",
        27.689300,
        85.339800,
    ),
    (
        "Sagarmatha Pharmacy",
        "pharmacy",
        "Jhamsikhel, Lalitpur 44700",
        "Lalitpur",
        "+977-1-5550231",
        "Prescription Medicines & Health Supplies",
        "Open Daily · 8:00 AM – 9:00 PM",
        27.676400,
        85.309000,
    ),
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
                CREATE TABLE IF NOT EXISTS hospitals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL,
                    facility_type VARCHAR(50) NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    phone VARCHAR(40),
                    emergency_phone VARCHAR(40),
                    overview TEXT,
                    city VARCHAR(80),
                    latitude DECIMAL(10, 7) NOT NULL,
                    longitude DECIMAL(10, 7) NOT NULL,
                    distance_km DECIMAL(6, 2) DEFAULT 0,
                    drive_mins INT DEFAULT 0,
                    specialty VARCHAR(255) DEFAULT NULL,
                    hours_badge VARCHAR(120),
                    opd_hours VARCHAR(120),
                    er_hours VARCHAR(120),
                    entrance VARCHAR(160),
                    tags VARCHAR(255),
                    services JSON,
                    departments JSON,
                    facilities JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            if not db.fetch_one("SELECT id FROM hospitals LIMIT 1"):
                for hospital in SAMPLE_HOSPITALS:
                    db.execute(
                        "INSERT INTO hospitals "
                        "(name, facility_type, address, city, phone, specialty, hours_badge, latitude, longitude) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        hospital,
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

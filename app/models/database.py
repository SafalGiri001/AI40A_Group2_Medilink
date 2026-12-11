import json

import config
import pymysql

class Database:
    """Handles all MySQL work for the app."""

    def __init__(self):
        """Open a database connection when the object is created."""
        self.__connection = pymysql.connect(      # NEW
            host=config.MYSQL_HOST,               # NEW
            user=config.MYSQL_USER,               # NEW
            password=config.MYSQL_PASSWORD,       # NEW
            database=config.MYSQL_DATABASE,       # NEW
            cursorclass=pymysql.cursors.DictCursor,  # NEW
        )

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
        """Close the database connection."""
        self.__connection.close()

    @staticmethod
    def create_tables():
        """Create the database tables if they do not exist yet."""
        db = Database()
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

            Database._ensure_columns(
                db,
                "users",
                {
                    "date_of_birth": "DATE NULL",
                    "phone": "VARCHAR(20) NULL",
                    "address": "VARCHAR(255) NULL",
                },
            )

            db.execute("""
                CREATE TABLE IF NOT EXISTS hospitals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL UNIQUE,
                    facility_type VARCHAR(50) NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    phone VARCHAR(30) NULL,
                    emergency_phone VARCHAR(30) NULL,
                    overview TEXT NULL,
                    city VARCHAR(100) NOT NULL DEFAULT 'Kathmandu',
                    latitude DECIMAL(10, 7) NOT NULL,
                    longitude DECIMAL(10, 7) NOT NULL,
                    distance_km DECIMAL(6, 2) NOT NULL DEFAULT 0,
                    drive_mins INT NOT NULL DEFAULT 0,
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

            Database._ensure_columns(
                db,
                "hospitals",
                {
                    "facility_type": "VARCHAR(50) NOT NULL",
                    "phone": "VARCHAR(30) NULL",
                    "emergency_phone": "VARCHAR(30) NULL",
                    "overview": "TEXT NULL",
                    "city": "VARCHAR(100) NOT NULL DEFAULT 'Kathmandu'",
                    "latitude": "DECIMAL(10, 7) NOT NULL",
                    "longitude": "DECIMAL(10, 7) NOT NULL",
                    "distance_km": "DECIMAL(6, 2) NOT NULL DEFAULT 0",
                    "drive_mins": "INT NOT NULL DEFAULT 0",
                    "hours_badge": "VARCHAR(100) NOT NULL DEFAULT 'Hours not confirmed'",
                    "opd_hours": "VARCHAR(150) NULL",
                    "er_hours": "VARCHAR(150) NULL",
                    "entrance": "VARCHAR(255) NULL",
                    "tags": "VARCHAR(255) NULL",
                    "services": "JSON NULL",
                    "departments": "JSON NULL",
                    "facilities": "JSON NULL",
                },
            )

            Database._seed_hospitals(db)

            if config.ADMIN_EMAIL and config.ADMIN_PASSWORD:
                admin = db.fetch_one(
                    "SELECT * FROM users WHERE email = %s", (config.ADMIN_EMAIL,)
                )
                if not admin:
                    from werkzeug.security import generate_password_hash

                    db.execute(
                        "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
                        (
                            "Admin",
                            config.ADMIN_EMAIL,
                            generate_password_hash(config.ADMIN_PASSWORD),
                            "admin",
                        ),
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
                "slug": "city-general-hospital",
                "name": "City General Hospital",
                "facility_type": "Hospital · Emergency department",
                "address": "Baneshwor, Kathmandu",
                "city": "Kathmandu",
                "distance_km": 1.2,
                "drive_mins": 4,
                "tags": "Emergency · Trauma · ICU",
                "entrance": "Emergency entrance on the east side.",
                "hours_badge": "Open 24 hours",
                "services_json": json.dumps(
                    ["Emergency & trauma", "ICU", "Diagnostic imaging", "Pharmacy"]
                ),
                "latitude": 27.6942,
                "longitude": 85.3373,
                "overview": "A multidisciplinary hospital providing emergency, outpatient, diagnostic, and inpatient care.",
                "phone": "+977 1-555-0100",
                "emergency_phone": "+977 1-555-0911",
                "opd_hours": "Sunday-Friday, 8:00 AM-8:00 PM",
                "er_hours": "Open 24 hours",
                "departments_json": json.dumps(
                    [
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
                        {
                            "name": "Diagnostics & Lab",
                            "tags": "Pathology · Imaging",
                            "doctor": "Chief Pathologist",
                            "role": "Diagnostic Wing",
                        },
                    ]
                ),
                "facilities_json": json.dumps(
                    [
                        {"name": "24/7 Emergency", "desc": "Rapid triage and urgent stabilization"},
                        {"name": "Diagnostic Lab & Imaging", "desc": "On-site blood work and scans"},
                        {"name": "Pharmacy", "desc": "Prescription medications available"},
                        {"name": "Inpatient Care", "desc": "Wards and patient monitoring"},
                    ]
                ),
            },
            {
                "slug": "kathmandu-trauma-center",
                "name": "Kathmandu Trauma Center",
                "facility_type": "Specialist emergency center",
                "address": "Kalanki, Kathmandu",
                "city": "Kathmandu",
                "distance_km": 2.8,
                "drive_mins": 9,
                "tags": "Trauma · Surgery · Ambulance",
                "entrance": "Ambulance bay at the main entrance.",
                "hours_badge": "Open 24 hours",
                "services_json": json.dumps(
                    ["Trauma surgery", "Ambulance", "Critical care", "Radiology"]
                ),
                "latitude": 27.6938,
                "longitude": 85.2807,
                "overview": "A specialist trauma center with rapid surgical and critical-care support.",
                "phone": "+977 1-555-0200",
                "emergency_phone": "+977 1-555-0922",
                "opd_hours": "Sunday-Friday, 9:00 AM-5:00 PM",
                "er_hours": "Open 24 hours",
                "departments_json": json.dumps(
                    [
                        {
                            "name": "Trauma Surgery",
                            "tags": "Emergency surgery · Orthopedics",
                            "doctor": "Trauma Surgeon",
                            "role": "Trauma Department",
                        },
                        {
                            "name": "Critical Care",
                            "tags": "ICU · Monitoring",
                            "doctor": "Intensivist",
                            "role": "Critical Care Unit",
                        },
                    ]
                ),
                "facilities_json": json.dumps(
                    [
                        {"name": "Ambulance Bay", "desc": "Direct emergency ambulance access"},
                        {"name": "Operating Theatres", "desc": "Emergency surgical suites"},
                        {"name": "Critical Care", "desc": "Intensive monitoring and support"},
                    ]
                ),
            },
            {
                "slug": "lalitpur-community-hospital",
                "name": "Lalitpur Community Hospital",
                "facility_type": "Community hospital",
                "address": "Patan, Lalitpur",
                "city": "Lalitpur",
                "distance_km": 4.1,
                "drive_mins": 14,
                "tags": "Emergency · Pediatrics · Pharmacy",
                "entrance": "Emergency entrance beside the parking area.",
                "hours_badge": "Emergency open 24 hours",
                "services_json": json.dumps(
                    ["Emergency care", "Pediatrics", "Laboratory", "Pharmacy"]
                ),
                "latitude": 27.6710,
                "longitude": 85.3240,
                "overview": "Community-focused acute care with outpatient and pediatric services.",
                "phone": "+977 1-555-0300",
                "emergency_phone": "+977 1-555-0933",
                "opd_hours": "Sunday-Friday, 8:00 AM-6:00 PM",
                "er_hours": "Open 24 hours",
                "departments_json": json.dumps(
                    [
                        {
                            "name": "Pediatrics",
                            "tags": "Children's care · Acute visits",
                            "doctor": "Pediatrician",
                            "role": "Pediatrics Department",
                        },
                        {
                            "name": "Emergency Medicine",
                            "tags": "Urgent triage · Stabilization",
                            "doctor": "Emergency Physician",
                            "role": "Emergency Department",
                        },
                    ]
                ),
                "facilities_json": json.dumps(
                    [
                        {"name": "Emergency Care", "desc": "Urgent assessment and stabilization"},
                        {"name": "Pediatric Clinic", "desc": "Care for infants and children"},
                        {"name": "Laboratory", "desc": "Routine diagnostic tests"},
                    ]
                ),
            },
        )

        hospital_columns = (
            "name",
            "facility_type",
            "address",
            "city",
            "distance_km",
            "drive_mins",
            "tags",
            "entrance",
            "hours_badge",
            "latitude",
            "longitude",
            "phone",
            "emergency_phone",
            "opd_hours",
            "er_hours",
            "overview",
            "services",
            "departments",
            "facilities",
        )

        for hospital in hospitals:
            db.execute(
                f"""
                INSERT IGNORE INTO hospitals ({", ".join(hospital_columns)})
                VALUES ({", ".join(["%s"] * len(hospital_columns))})
                """,
                (
                    hospital["name"],
                    hospital["facility_type"],
                    hospital["address"],
                    hospital["city"],
                    hospital["distance_km"],
                    hospital["drive_mins"],
                    hospital["tags"],
                    hospital["entrance"],
                    hospital["hours_badge"],
                    hospital["latitude"],
                    hospital["longitude"],
                    hospital["phone"],
                    hospital["emergency_phone"],
                    hospital["opd_hours"],
                    hospital["er_hours"],
                    hospital["overview"],
                    hospital["services_json"],
                    hospital["departments_json"],
                    hospital["facilities_json"],
                ),
            )
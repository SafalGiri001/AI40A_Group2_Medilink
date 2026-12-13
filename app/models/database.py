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
            db.execute("""
                CREATE TABLE IF NOT EXISTS hospital_directory (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    slug VARCHAR(80) NOT NULL UNIQUE,
                    name VARCHAR(150) NOT NULL,
                    category VARCHAR(40) NOT NULL DEFAULT 'general',
                    category_label VARCHAR(60) NOT NULL DEFAULT 'General Hospital',
                    city VARCHAR(80) NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    phone VARCHAR(40) NOT NULL,
                    specialty VARCHAR(160) NOT NULL,
                    services_summary TEXT NOT NULL,
                    hours_text VARCHAR(80) NOT NULL DEFAULT 'Open 24 Hours',
                    open_24_7 TINYINT(1) NOT NULL DEFAULT 1,
                    lat DECIMAL(9, 6) NULL,
                    lng DECIMAL(9, 6) NULL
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


import pymysql
from werkzeug.security import generate_password_hash

import config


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

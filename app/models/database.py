from werkzeug.security import generate_password_hash
import config
import pymysql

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
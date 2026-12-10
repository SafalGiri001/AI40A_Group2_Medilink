from werkzeug.security import generate_password_hash
import config
import pymysql

SAMPLE_DOCTORS = (
    ("Dr. Aarav Shrestha", "Cardiology", "MBBS, MD Cardiology", "Norvic International Hospital", 14, 1200, 1),
    ("Dr. Binita Gurung", "Dermatology", "MBBS, MD Dermatology", "Grande International Hospital", 9, 800, 1),
    ("Dr. Chirag Thapa", "Orthopaedics", "MBBS, MS Orthopaedics", "B&B Hospital", 11, 900, 0),
    ("Dr. Deepika Rai", "Paediatrics", "MBBS, MD Paediatrics", "Patan Academy of Health Sciences", 7, 700, 1),
    ("Dr. Eshan Maharjan", "Neurology", "MBBS, DM Neurology", "Teaching Hospital, Maharajgunj", 16, 1500, 1),
    ("Dr. Fabiola Shrestha", "General Medicine", "MBBS, MD Internal Medicine", "Civil Service Hospital", 5, 600, 1),
    ("Dr. Gaurav Adhikari", "Gastroenterology", "MBBS, MD, DM Gastroenterology", "Bir Hospital", 12, 1300, 0),
    ("Dr. Hira Kumari Tamang", "Gynaecology", "MBBS, MD Obstetrics & Gynaecology", "Paropakar Maternity & Women's Hospital", 10, 850, 1),
    ("Dr. Ishwar Prasad Yadav", "ENT", "MBBS, MS ENT", "KIST Medical College", 8, 700, 1),
    ("Dr. Jyoti Bhandari", "Ophthalmology", "MBBS, MS Ophthalmology", "Tilganga Institute of Ophthalmology", 13, 950, 1),
    ("Dr. Kiran Bhattarai", "Psychiatry", "MBBS, MD Psychiatry", "Patan Academy of Health Sciences", 6, 900, 0),
    ("Dr. Laxmi Devi Maharjan", "Dentistry", "BDS, MDS", "People's Dental College", 9, 500, 1),
    ("Dr. Manish Karki", "Pulmonology", "MBBS, MD, DM Pulmonology", "Grande International Hospital", 11, 1250, 1),
    ("Dr. Nisha Shrestha", "Nephrology", "MBBS, MD, DM Nephrology", "Shahid Dharmabhakta National Transplant Centre", 15, 1600, 0),
    ("Dr. Om Prakash Sharma", "Endocrinology", "MBBS, MD, DM Endocrinology", "Norvic International Hospital", 10, 1350, 1),
    ("Dr. Pratima Koirala", "Oncology", "MBBS, MD, DM Medical Oncology", "Bhaktapur Cancer Hospital", 12, 1700, 1),
    ("Dr. Rabin Thapa", "Radiology", "MBBS, MD Radiology", "B&B Hospital", 7, 750, 0),
    ("Dr. Sushma Gurung", "Anaesthesiology", "MBBS, MD Anaesthesiology", "Teaching Hospital, Maharajgunj", 9, 800, 1),
    ("Dr. Tenzin Dolma Sherpa", "Rheumatology", "MBBS, MD, DM Rheumatology", "Patan Academy of Health Sciences", 8, 1400, 1),
    ("Dr. Ujjwal Khadka", "Urology", "MBBS, MS, MCh Urology", "Bir Hospital", 13, 1450, 1),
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
                    available TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
                for doctor in SAMPLE_DOCTORS:
                    db.execute(
                        "UPDATE doctors SET available = %s WHERE name = %s",
                        (doctor[6], doctor[0]),
                    )

            existing = {row["name"] for row in db.fetch_all("SELECT name FROM doctors")}
            for doctor in SAMPLE_DOCTORS:
                if doctor[0] not in existing:
                    db.execute(
                        "INSERT INTO doctors (name, specialty, qualification, hospital, experience_years, consultation_fee, available) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        doctor,
                    )
        finally:
            db.close()
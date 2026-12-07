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
    
        db.close()
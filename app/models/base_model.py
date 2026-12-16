from abc import ABC, abstractmethod
from app.models.database import Database


class BaseModel(ABC):
    """Abstract base class for all models."""

    @property
    @abstractmethod
    def table(self):
        """Every child model must give its database table name."""
        pass

    def find_by_id(self, record_id):
        """Find a single record by its ID."""
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT * FROM {self.table} WHERE id = %s", (record_id,)
            )
        finally:
            db.close()

    def find_by(self, column, value):
        """Find a single record by any column. Example: find_by('email', '[email protected]')"""
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT * FROM {self.table} WHERE {column} = %s", (value,)
            )
        finally:
            db.close()

    def find_all(self, order_by="id"):
        """Get all records from the table, ordered by a column."""
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT * FROM {self.table} ORDER BY {order_by}"
            )
        finally:
            db.close()

    def count_all(self):
        """Count total records in the table."""
        db = Database()
        try:
            return db.fetch_one(f"SELECT COUNT(*) AS total FROM {self.table}")["total"]
        finally:
            db.close()

    def delete_by_id(self, record_id):
        """Delete a record by its ID."""
        db = Database()
        try:
            db.execute(f"DELETE FROM {self.table} WHERE id = %s", (record_id,))
        finally:
            db.close()

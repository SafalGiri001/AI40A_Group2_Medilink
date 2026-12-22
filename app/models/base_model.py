import re
from abc import ABC, abstractmethod

from app.models import Database

VALID_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class BaseModel(ABC):
    """Abstract base class for all models."""

    @staticmethod
    def check_name(name):
        """Allow only simple column names in SQL."""
        if not VALID_NAME.fullmatch(name):
            raise ValueError(f"Invalid column name: {name!r}")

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
        self.check_name(column)
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT * FROM {self.table} WHERE {column} = %s", (value,)
            )
        finally:
            db.close()

    def find_all(self, order_by="id"):
        """Get all records from the table, ordered by a column."""
        self.check_name(order_by)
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


check_name = BaseModel.check_name

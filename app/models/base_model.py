from abc import ABC, abstractmethod
import re
from app.models.database import Database

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class BaseModel(ABC):
    """Abstract base class for all models."""

    allowed_columns = None

    @property
    @abstractmethod
    def table(self):
        """Every child model must give its database table name."""
        pass

    def _identifier(self, name, *, check_allowed=False):
        if not isinstance(name, str) or not _IDENT_RE.fullmatch(name):
            raise ValueError(f"Invalid SQL identifier: {name!r}")
        if check_allowed and self.allowed_columns is not None:
            if name not in self.allowed_columns:
                raise ValueError(f"Disallowed column for {self.table}: {name!r}")
        return f"`{name}`"

    def _order_clause(self, order_by):
        if not isinstance(order_by, str) or not order_by.strip():
            raise ValueError("order_by must be a non-empty string")
        parts = order_by.strip().split()
        col = self._identifier(parts[0], check_allowed=True)
        if len(parts) == 1:
            return f"{col} ASC"
        if len(parts) == 2 and parts[1].upper() in ("ASC", "DESC"):
            return f"{col} {parts[1].upper()}"
        raise ValueError(f"Invalid order_by clause: {order_by!r}")

    def find_by_id(self, record_id):
        """Find a single record by its ID."""
        tbl = self._identifier(self.table)
        db = Database()
        try:
            return db.fetch_one(f"SELECT * FROM {tbl} WHERE id = %s", (record_id,))
        finally:
            db.close()

    def find_by(self, column, value):
        """Find a single record by a validated column name."""
        tbl = self._identifier(self.table)
        col = self._identifier(column, check_allowed=True)
        db = Database()
        try:
            return db.fetch_one(f"SELECT * FROM {tbl} WHERE {col} = %s", (value,))
        finally:
            db.close()

    def find_all(self, order_by="id"):
        """Get all records from the table, ordered by a validated column."""
        tbl = self._identifier(self.table)
        order_sql = self._order_clause(order_by)
        db = Database()
        try:
            return db.fetch_all(f"SELECT * FROM {tbl} ORDER BY {order_sql}")
        finally:
            db.close()

    def count_all(self):
        """Count total records in the table."""
        tbl = self._identifier(self.table)
        db = Database()
        try:
            result = db.fetch_one(f"SELECT COUNT(*) AS total FROM {tbl}")
            return result["total"] if result else 0
        finally:
            db.close()

    def delete_by_id(self, record_id):
        """Delete a record by its ID."""
        tbl = self._identifier(self.table)
        db = Database()
        try:
            db.execute(f"DELETE FROM {tbl} WHERE id = %s", (record_id,))
        finally:
            db.close()
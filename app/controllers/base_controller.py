# app/controllers/base_controller.py
from app.models.database import Database


class BaseController:
    def query_one(self, sql, params=(), default=None):
        db = Database()
        try:
            row = db.fetch_one(sql, params)
            return row if row is not None else default
        except Exception:
            return default
        finally:
            db.close()

    def query_all(self, sql, params=(), default=None):
        if default is None:
            default = []
        db = Database()
        try:
            rows = db.fetch_all(sql, params)
            return rows if rows is not None else default
        except Exception:
            return default
        finally:
            db.close()
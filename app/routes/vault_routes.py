from flask import Blueprint

from app.controllers.vault_controller import VaultController


class VaultRoutes:
    def __init__(self):
        self.bp = Blueprint("vault", __name__)
        self.controller = VaultController()

    def register(self):
        self.bp.add_url_rule("/vault", "vault", self.controller.vault)
        self.bp.add_url_rule("/my-health", "my_health", self.controller.vault)
        self.bp.add_url_rule(
            "/vault/upload",
            "upload_record",
            self.controller.upload_record,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/vault/records/<int:record_id>/file",
            "record_file",
            self.controller.record_file,
        )
        self.bp.add_url_rule(
            "/vault/records/<int:record_id>/update",
            "update_record",
            self.controller.update_record,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/vault/share-links",
            "create_share_link",
            self.controller.create_share_link,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/vault/share-links/<int:link_id>/revoke",
            "revoke_share_link",
            self.controller.revoke_share_link,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/vault/export",
            "export_records",
            self.controller.export_records,
        )

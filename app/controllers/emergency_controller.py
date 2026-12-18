import hashlib
import re
import struct
import zlib

import qrcode
import qrcode.image.svg
from flask import (
    Response,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from itsdangerous import BadSignature, URLSafeSerializer

from app.controllers.base_controller import BaseController
from app.models.emergency_contact_model import EmergencyContactModel
from app.models.facility_model import FacilityModel
from app.models.user_model import UserModel

BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
EMERGENCY_FIELDS = (
    "blood_group",
    "allergies",
    "medical_conditions",
    "medications",
    "emergency_contact_name",
    "emergency_contact_phone",
)
TEXT_LIMITS = {
    "allergies": 500,
    "medical_conditions": 500,
    "medications": 500,
    "emergency_contact_name": 120,
    "emergency_contact_phone": 30,
}
PHONE_PATTERN = re.compile(r"\+?[0-9][0-9\s()-]{6,24}")


def _serializer():
    return URLSafeSerializer(current_app.secret_key, salt="medilink-emergency-card")


def make_emergency_token(user_id):
    return _serializer().dumps({"uid": int(user_id)})


def read_emergency_token(token):
    try:
        data = _serializer().loads(token)
    except BadSignature:
        return None
    if not isinstance(data, dict):
        return None
    uid = data.get("uid")
    if isinstance(uid, bool) or not isinstance(uid, int) or uid <= 0:
        return None
    return uid


def _emergency_qr_text(profile):
    lines = [
        "MediLink Emergency Medical Info",
        f"Name: {profile.get('name') or 'MediLink Patient'}",
    ]
    for field, label in (
        ("blood_group", "Blood group"),
        ("allergies", "Allergies"),
        ("medical_conditions", "Medical conditions"),
        ("medications", "Medications"),
    ):
        value = (profile.get(field) or "").strip()
        if value:
            lines.append(f"{label}: {value}")

    contact_name = (profile.get("emergency_contact_name") or "").strip()
    contact_phone = (profile.get("emergency_contact_phone") or "").strip()
    if contact_name and contact_phone:
        lines.append(f"Emergency contact: {contact_name} - {contact_phone}")
    elif contact_name or contact_phone:
        lines.append(f"Emergency contact: {contact_name or contact_phone}")

    lines.append(
        "In a serious emergency, contact local emergency services immediately."
    )
    updated = profile.get("emergency_updated_at")
    if updated:
        stamp = (
            updated.strftime("%Y-%m-%d %H:%M:%S")
            if hasattr(updated, "strftime")
            else str(updated)
        )
        lines.append(f"Last updated: {stamp}")
    return "\n".join(lines)


def _qr_png_bytes(matrix, scale=10):
    width = len(matrix[0]) * scale
    height = len(matrix) * scale
    rows = []
    for row in matrix:
        pixels = b"".join((b"\x00" if cell else b"\xff") * scale for cell in row)
        line = b"\x00" + pixels
        rows.extend([line] * scale)
    raw = b"".join(rows)

    def chunk(tag, data):
        checksum = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", checksum)

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


class EmergencyController(BaseController):
    def __init__(self):
        self.user_model = UserModel()

    def emergency_contact(self):
        return render_template("emergency-contact.html")

    def emergency_support(self):
        return render_template("emergency-support.html")

    def api_contacts(self):
        return jsonify(EmergencyContactModel.grouped())

    def emergency_finder(self):
        radius = request.args.get("radius", type=int)
        sort = request.args.get("sort", "distance")
        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)
        if radius not in (None, 5, 10, 20):
            radius = None
        if sort not in ("distance", "name"):
            sort = "distance"

        hospitals = FacilityModel.get_all(
            radius_km=radius,
            sort=sort,
            latitude=latitude if latitude is not None else 27.7172,
            longitude=longitude if longitude is not None else 85.3240,
        )
        return render_template(
            "emergencyfinder.html",
            hospitals=hospitals,
            radius=radius,
            sort=sort,
        )

    def emergency_qr(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to set up your emergency QR card.",
                "error",
                "auth.login",
            )
        user_id = self.get_current_user_id()
        if self.user_model.find_by_id(user_id) is None:
            return self.flash_and_redirect(
                "Your account could not be found. Please log in again.",
                "error",
                "auth.login",
            )

        if request.method == "POST":
            form = self._form_from_request()
            errors = self._validate_emergency_form(form)
            if not errors:
                self.user_model.update_emergency_info(user_id, form)
                flash(
                    "Emergency details saved. Your QR card is ready to print.",
                    "success",
                )
                return redirect(url_for("emergency.emergency_qr"))
            return self._render_qr_page(user_id, form=form, errors=errors), 400

        return self._render_qr_page(user_id)

    def emergency_qr_image(self, token):
        if read_emergency_token(token) is None:
            abort(404)

        qr = self._qr_for_token(token)
        image = qr.make_image(image_factory=qrcode.image.svg.SvgPathFillImage)
        svg = image.to_string()
        if isinstance(svg, bytes):
            svg = svg.decode("utf-8")
        svg = re.sub(
            r'(<svg\b[^>]*?)\swidth="[^"]*"\s+height="[^"]*"',
            r'\1 width="100%" height="100%"',
            svg,
            count=1,
        )

        response = Response(svg, mimetype="image/svg+xml")
        response.headers["Cache-Control"] = "no-store"
        if request.args.get("download") == "1":
            response.headers["Content-Disposition"] = (
                'attachment; filename="medilink-emergency-qr.svg"'
            )
        return response

    def emergency_qr_png(self, token):
        if read_emergency_token(token) is None:
            abort(404)

        qr = self._qr_for_token(token)
        png = _qr_png_bytes(qr.get_matrix(), scale=10)
        response = Response(png, mimetype="image/png")
        response.headers["Cache-Control"] = "no-store"
        if request.args.get("download") == "1":
            response.headers["Content-Disposition"] = (
                'attachment; filename="medilink-emergency-qr.png"'
            )
        return response

    def _qr_for_token(self, token):
        user_id = read_emergency_token(token)
        row = self.user_model.find_emergency_profile(user_id)
        profile = self._profile_from_row(row) if row else {}
        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(_emergency_qr_text(profile))
        qr.make(fit=True)
        return qr

    def _render_qr_page(self, user_id, form=None, errors=None):
        row = self.user_model.find_emergency_profile(user_id)
        profile = self._profile_from_row(row or {})
        token = make_emergency_token(user_id)
        version = hashlib.sha256(
            _emergency_qr_text(profile).encode("utf-8")
        ).hexdigest()[:10]
        return render_template(
            "emergency-qr.html",
            profile=profile,
            form=form if form is not None else profile,
            errors=errors or [],
            blood_groups=BLOOD_GROUPS,
            token=token,
            qr_image_url=url_for(
                "emergency.emergency_qr_image", token=token, v=version
            ),
            qr_png_url=url_for("emergency.emergency_qr_png", token=token, v=version),
            qr_download_url=url_for(
                "emergency.emergency_qr_png", token=token, download=1, v=version
            ),
        )

    @staticmethod
    def _form_from_request():
        return {
            field: request.form.get(field, "").strip() for field in EMERGENCY_FIELDS
        }

    @staticmethod
    def _validate_emergency_form(form):
        errors = []
        if form["blood_group"] and form["blood_group"] not in BLOOD_GROUPS:
            errors.append("Choose a valid blood group.")
        for field, label in (
            ("allergies", "Allergies"),
            ("medical_conditions", "Medical conditions"),
            ("medications", "Medications"),
            ("emergency_contact_name", "Emergency contact name"),
        ):
            if len(form[field]) > TEXT_LIMITS[field]:
                errors.append(
                    f"{label} must be {TEXT_LIMITS[field]} characters or fewer."
                )

        name = form["emergency_contact_name"]
        phone = form["emergency_contact_phone"]
        if len(phone) > TEXT_LIMITS["emergency_contact_phone"]:
            errors.append("Emergency contact phone must be 30 characters or fewer.")
        elif bool(name) != bool(phone):
            errors.append(
                "Enter both the emergency contact name and phone number, or leave both blank."
            )
        elif phone and not PHONE_PATTERN.fullmatch(phone):
            errors.append("Enter a valid emergency contact phone number.")
        return errors

    @staticmethod
    def _profile_from_row(row):
        blood_group = (row.get("blood_group") or "").strip()
        if blood_group == "Not recorded":
            blood_group = ""
        allergies = (row.get("allergies") or "").strip()
        if allergies == "None recorded":
            allergies = ""
        return {
            "name": row.get("name") or "",
            "phone": row.get("phone") or "",
            "blood_group": blood_group,
            "allergies": allergies,
            "medical_conditions": (row.get("medical_conditions") or "").strip(),
            "medications": (row.get("medications") or "").strip(),
            "emergency_contact_name": (
                row.get("emergency_contact_name") or ""
            ).strip(),
            "emergency_contact_phone": (
                row.get("emergency_contact_phone") or ""
            ).strip(),
            "emergency_updated_at": row.get("emergency_updated_at"),
        }
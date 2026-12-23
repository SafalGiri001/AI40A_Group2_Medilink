from flask import redirect, request, session, url_for

# Patient-portal paths that an Admin should reach through the Admin dashboard.
ADMIN_PORTAL_PATHS = (
    ("/doctors", "healthcare"),
    ("/find-hospital", "healthcare"),
    ("/map", "healthcare"),
    ("/hospitalsearch", "healthcare"),
    ("/hospitalprofile", "healthcare"),
    ("/prescriptions", "users"),
    ("/prescription-checker", "users"),
    ("/health-history", "users"),
    ("/vault", "users"),
    ("/my-health", "users"),
    ("/profile", "users"),
    ("/emergency-support", "emergency"),
    ("/emergency-contact", "emergency"),
    ("/emergencyfinder", "emergency"),
    ("/emergency-qr", "emergency"),
)


def _admin_tab_for(path):
    for prefix, tab in ADMIN_PORTAL_PATHS:
        if path == prefix or path.startswith(prefix + "/"):
            return tab
    return None


def redirect_admin_from_patient_portal():
    role = str(session.get("role") or "").strip().lower()
    if role != "admin":
        return None
    if request.path.startswith("/vault/shared/"):
        return None

    tab = _admin_tab_for(request.path)
    if not tab:
        return None
    return redirect(url_for("dashboard.dashboard", tab=tab))


def register_admin_portal_guard(app):
    app.before_request(redirect_admin_from_patient_portal)

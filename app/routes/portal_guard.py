from flask import redirect, request, session, url_for

# Patient-portal paths that an Admin should reach through the Admin console.
ADMIN_PORTAL_PATHS = (
    ("/doctors", "admin.healthcare"),
    ("/find-hospital", "admin.healthcare"),
    ("/map", "admin.map"),
    ("/find-care", "admin.healthcare"),
    ("/hospitalsearch", "admin.healthcare"),
    ("/hospitalprofile", "admin.healthcare"),
    ("/prescriptions", "admin.users"),
    ("/prescription-checker", "admin.users"),
    ("/health-history", "admin.users"),
    ("/vault", "admin.users"),
    ("/my-health", "admin.users"),
    ("/profile", "admin.profile"),
    ("/emergency-support", "admin.emergency"),
    ("/emergency-contact", "admin.emergency"),
    ("/emergencyfinder", "admin.emergency"),
    ("/emergency-qr", "admin.emergency"),
)


def _admin_endpoint_for(path):
    for prefix, endpoint in ADMIN_PORTAL_PATHS:
        if path == prefix or path.startswith(prefix + "/"):
            return endpoint
    return None


def redirect_admin_from_patient_portal():
    role = str(session.get("role") or "").strip().lower()
    if role != "admin":
        return None
    if request.path.startswith("/vault/shared/"):
        return None

    endpoint = _admin_endpoint_for(request.path)
    if not endpoint:
        return None
    return redirect(url_for(endpoint))


def register_admin_portal_guard(app):
    app.before_request(redirect_admin_from_patient_portal)

from app.routes.base_routes import BaseRoutes
from app.routes.admin_routes import AdminRoutes
from app.routes.auth_routes import AuthRoutes
from app.routes.dashboard_routes import DashboardRoutes
from app.routes.doctor_routes import DoctorRoutes
from app.routes.emergency_routes import EmergencyRoutes
from app.routes.hospital_routes import HospitalRoutes
from app.routes.health_history_routes import HealthHistoryRoutes
from app.routes.map_routes import MapRoutes
from app.routes.medibot_routes import MediBotRoutes
from app.routes.pages_routes import PagesRoutes
from app.routes.prescription_routes import PrescriptionRoutes
from app.routes.prescription_records_routes import PrescriptionRecordsRoutes
from app.routes.profile_routes import ProfileRoutes
from app.routes.vault_routes import VaultRoutes

ROUTE_CLASSES = (
    AdminRoutes,
    AuthRoutes,
    DashboardRoutes,
    DoctorRoutes,
    EmergencyRoutes,
    HospitalRoutes,
    HealthHistoryRoutes,
    MapRoutes,
    MediBotRoutes,
    PagesRoutes,
    PrescriptionRoutes,
    PrescriptionRecordsRoutes,
    ProfileRoutes,
    VaultRoutes,
)


def register_routes(app):
    for route_class in ROUTE_CLASSES:
        routes = route_class()
        routes.register()
        app.register_blueprint(routes.bp)

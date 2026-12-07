from flask import Flask


def create_app():
    app = Flask(__name__)

     # step 2: Initialize database tables
    with app.app_context():
        Database.create_tables()

    from app.routes.admin_routes import AdminRoutes
    from app.routes.auth_routes import AuthRoutes
    from app.routes.dashboard_routes import DashboardRoutes
    from app.routes.emergency_routes import EmergencyRoutes
    from app.routes.map_routes import MapRoutes
    from app.routes.pages_routes import PagesRoutes
    from app.routes.profile_routes import ProfileRoutes

    PagesRoutes(app).register()
    AuthRoutes(app).register()
    DashboardRoutes(app).register()
    MapRoutes(app).register()
    EmergencyRoutes(app).register()
    ProfileRoutes(app).register()
    AdminRoutes(app).register()

    return app

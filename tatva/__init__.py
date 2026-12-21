"""Tatva application factory."""
import os

from flask import Flask

from auth import register_auth
from config import Config
from tatva.database import init_app as init_database


def create_app(test_config=None):
    """Create and configure a Tatva application instance."""
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(Config)
    os.makedirs(app.instance_path, exist_ok=True)

    if test_config:
        app.config.update(test_config)

    # Keep auth and new platform content in the same application database by
    # default. Existing legacy databases remain untouched during migration.
    app.config.setdefault("AUTH_DATABASE", app.config["DATABASE"])

    register_auth(app)
    init_database(app)

    from tatva.routes.main import main_bp
    from tatva.routes.legacy import legacy_bp, close_legacy_connections

    app.register_blueprint(main_bp)
    app.register_blueprint(legacy_bp)
    app.teardown_appcontext(close_legacy_connections)

    return app

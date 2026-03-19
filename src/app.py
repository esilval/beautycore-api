"""Application factory: SQLAlchemy, migraciones y blueprints de dominio."""

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS

from src.modules.booking import booking_bp
from src.modules.identity import identity_bp
from src.modules.inventory import inventory_bp
from src.shared.config import Config
from src.shared.database import db, migrate
from src.shared.exceptions import register_error_handlers


def create_app(config_class: type = Config) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(app)

    db.init_app(app)
    migrate.init_app(app, db)

    from src.modules.booking import models as _booking_models  # noqa: F401
    from src.modules.identity import models as _identity_models  # noqa: F401
    from src.modules.inventory import models as _inventory_models  # noqa: F401

    register_error_handlers(app)

    app.register_blueprint(identity_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(booking_bp)

    @app.get("/health")
    def health():
        return jsonify(status="ok"), 200

    return app

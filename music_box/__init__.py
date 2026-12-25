from flask import Flask
from dotenv import load_dotenv
from .extensions import db, migrate


def create_app(config_name=None):
    load_dotenv()

    from .config import config_map, DevelopmentConfig

    app = Flask(__name__)

    selected_config = config_map.get(
        config_name, DevelopmentConfig
    )

    app.config.from_object(selected_config)

    db.init_app(app)

    from . import models

    migrate.init_app(app, db)

    from .routes import bp
    app.register_blueprint(bp)

    return app

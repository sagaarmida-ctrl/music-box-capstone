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

    # Standard JSON error helper
    def json_error(error, code, message):
        response = error.get_response()

        response.set_data(app.json.dumps({
            "code": code,
            "message": message
        }))

        response.content_type = "application/json"

        return response

    # App-level error handlers
    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(500)
    def handle_http_error(error):

        errors = {
            400: ("BAD_REQUEST", "Bad request"),
            401: ("UNAUTHORIZED", "Unauthorized"),
            403: ("FORBIDDEN", "Access forbidden"),
            404: ("NOT_FOUND", "Resource not found"),
            405: ("METHOD_NOT_ALLOWED", "Method not allowed"),
            500: ("INTERNAL_ERROR", "Internal server error")
        }

        code, message = errors[error.code]

        return json_error(error, code, message)

    return app
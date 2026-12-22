import logging
from datetime import date

from flask import Flask, jsonify, render_template

from config import Config
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.booking_routes import booking_bp
from routes.room_routes import room_bp
from services import dynamodb_service as db
from services.auth_service import current_user

logging.basicConfig(level=logging.INFO)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    @app.context_processor
    def inject_globals():
        return {
            "current_user": current_user(),
            "today": date.today().isoformat(),
            "storage_backend": app.config.get("STORAGE_BACKEND"),
        }

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="That page could not be found."), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    app.register_blueprint(auth_bp)
    app.register_blueprint(room_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(admin_bp)

    @app.route("/health")
    def health():
        status = db.aws_status()
        status["ok"] = True
        if status["storage_backend"] == "dynamodb" and not status.get("dynamodb_ready"):
            status["ok"] = False
            return jsonify(status), 503
        return jsonify(status)

    with app.app_context():
        db.init_storage()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)

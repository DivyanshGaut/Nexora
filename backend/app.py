from typing import Any

from flask import Flask, jsonify
from flask_cors import CORS

from config import Config
from db import init_db
from routes.auth import auth_bp
from routes.career import career_bp
from routes.jobs import jobs_bp
from routes.notifications import notifications_bp
from routes.resumes import resumes_bp
from seed import seed_database


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

    CORS(
        app,
        resources={r"/api/*": {"origins": "*"}},
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    init_db()
    seed_database()

    app.register_blueprint(auth_bp)
    app.register_blueprint(resumes_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(career_bp)
    app.register_blueprint(notifications_bp)

    @app.route("/api/health", methods=["GET"])
    def health() -> Any:
        return jsonify({
            "status": "ok",
            "service": "NEXORA AI Career Intelligence API",
            "google_oauth_client_configured": bool(Config.GOOGLE_CLIENT_ID),
        }), 200

    @app.errorhandler(413)
    def too_large(_err: Any) -> Any:
        return jsonify({"error": "File exceeds maximum 10 MB upload limit."}), 413

    @app.errorhandler(404)
    def not_found(_err: Any) -> Any:
        return jsonify({"error": "API endpoint not found."}), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=False)

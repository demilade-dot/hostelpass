from flask import Flask, jsonify
from flask_wtf.csrf import CSRFProtect

from config import Config
from app.database.db import close_db, init_db
from app.auth import auth
from app.student import student
from app.porter import porter
from app.notifications import notifications

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    app.config.from_object(Config)

    csrf.init_app(app)
    app.teardown_appcontext(close_db)

    app.register_blueprint(auth)
    app.register_blueprint(student)
    app.register_blueprint(porter)
    app.register_blueprint(notifications)

    with app.app_context():
        init_db()

    @app.route("/")
    def home():
        return jsonify({
            "app": "HostelPass",
            "message": "HostelPass server is running.",
            "status": "success"
        })

    @app.route("/health")
    def health():
        return jsonify({
            "status": "healthy",
            "database": "initialized"
        })

    return app

import os

from flask import Flask, jsonify
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash

from config import Config
from app.database.db import close_db, init_db, get_db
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

        full_name = os.getenv("BOOTSTRAP_PORTER_NAME")
        login_id = os.getenv("BOOTSTRAP_PORTER_ID")
        email = os.getenv("BOOTSTRAP_PORTER_EMAIL")
        password = os.getenv("BOOTSTRAP_PORTER_PASSWORD")

        print("BOOTSTRAP CHECK:", {
            "name": bool(full_name),
            "id": bool(login_id),
            "email": bool(email),
            "password": bool(password)
        }, flush=True)

        if not all([full_name, login_id, email, password]):
            app.logger.warning(
                "PORTER BOOTSTRAP: Skipped — one or more environment variables are missing."
            )
        else:
            db = get_db()

            existing = db.execute(
                "SELECT id FROM users WHERE matric_number = ? OR email = ?",
                (login_id.strip().upper(), email.strip().lower())
            ).fetchone()

            if existing:
                app.logger.warning(
                    "PORTER BOOTSTRAP: Skipped — login ID or email already exists."
                )
            else:
                db.execute(
                    """
                    INSERT INTO users
                    (full_name, matric_number, email, password_hash, role)
                    VALUES (?, ?, ?, ?, 'porter')
                    """,
                    (
                        full_name.strip(),
                        login_id.strip().upper(),
                        email.strip().lower(),
                        generate_password_hash(password)
                    )
                )
                db.commit()

                app.logger.warning(
                    "PORTER BOOTSTRAP: Porter account created successfully."
                )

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

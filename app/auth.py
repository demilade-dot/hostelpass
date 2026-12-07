from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from app.database.db import get_db

auth = Blueprint("auth", __name__)


@auth.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        matric_number = request.form.get("matric_number", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not matric_number or not email or not password:
            flash("All fields are required.", "error")
            return render_template("auth/register.html")

        if len(full_name) < 3:
            flash("Please enter a valid full name.", "error")
            return render_template("auth/register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/register.html")

        db = get_db()

        existing_user = db.execute(
            "SELECT id FROM users WHERE matric_number = ? OR email = ?",
            (matric_number, email)
        ).fetchone()

        if existing_user:
            flash("Matric number or email already registered.", "error")
            return render_template("auth/register.html")

        password_hash = generate_password_hash(password)

        cursor = db.execute(
            """
            INSERT INTO users (full_name, matric_number, email, password_hash)
            VALUES (?, ?, ?, ?)
            """,
            (full_name, matric_number, email, password_hash)
        )

        db.commit()

        session.clear()
        session["user_id"] = cursor.lastrowid
        session["role"] = "student"

        flash("Registration successful. Welcome to HostelPass!", "success")
        return redirect(url_for("auth.welcome"))

    return render_template("auth/register.html")


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        matric_number = request.form.get("matric_number", "").strip().upper()
        password = request.form.get("password", "")

        if not matric_number or not password:
            flash("Enter your matric number and password.", "error")
            return render_template("auth/login.html")

        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE matric_number = ?",
            (matric_number,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid matric number or password.", "error")
            return render_template("auth/login.html")

        if not user["is_active"]:
            flash("This account has been disabled.", "error")
            return render_template("auth/login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]

        flash("Login successful.", "success")
        return redirect(url_for("auth.welcome"))

    return render_template("auth/login.html")


@auth.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@auth.route("/welcome")
def welcome():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    db = get_db()

    user = db.execute(
        "SELECT full_name, matric_number, role FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    if user is None:
        session.clear()
        return redirect(url_for("auth.login"))

    return render_template("auth/welcome.html", user=user)
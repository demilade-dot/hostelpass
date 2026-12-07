
from flask import Blueprint, render_template, session, request, redirect, url_for, flash

from app.database.db import get_db
from app.decorators import role_required
from app.services.request_service import create_exit_request, cancel_exit_request
from app.services.notification_service import create_notification
from app.services.activity_service import log_activity

student = Blueprint("student", __name__, url_prefix="/student")


@student.route("/dashboard")
@role_required("student")
def dashboard():
    db = get_db()

    student_data = db.execute(
        """
        SELECT full_name, matric_number
        FROM users
        WHERE id = ?
        """,
        (session["user_id"],),
    ).fetchone()

    if student_data is None:
        session.clear()
        return "Student account not found.", 404

    return render_template("student/dashboard.html", student=student_data)


@student.route("/requests/new", methods=["GET", "POST"])
@role_required("student")
def new_request():
    if request.method == "POST":
        exit_type = request.form.get("exit_type", "").strip()
        departure_date = request.form.get("departure_date", "").strip()
        expected_return_date = request.form.get("expected_return_date", "").strip()
        emergency_reason = request.form.get("emergency_reason", "").strip()

        success, message = create_exit_request(
            student_id=session["user_id"],
            exit_type=exit_type,
            departure_date=departure_date,
            expected_return_date=expected_return_date or None,
            emergency_reason=emergency_reason or None,
        )

        flash(message, "success" if success else "error")

        if success:
            db = get_db()

            student_name = db.execute(
                "SELECT full_name FROM users WHERE id = ?",
                (session["user_id"],),
            ).fetchone()["full_name"]

            new_request = db.execute(
                """
                SELECT id
                FROM exit_requests
                WHERE student_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (session["user_id"],),
            ).fetchone()

            request_id = new_request["id"] if new_request else None

            log_activity(
                actor_id=session["user_id"],
                action="Request Submitted",
                details=f"Student submitted a {exit_type} exit request.",
                exit_request_id=request_id
            )

            porters = db.execute(
                "SELECT id FROM users WHERE role = 'porter' AND is_active = 1"
            ).fetchall()

            for porter in porters:
                create_notification(
                    recipient_id=porter["id"],
                    message=f"{student_name} submitted a new {exit_type} exit request.",
                    notification_type="new_request",
                    exit_request_id=request_id
                )

            return redirect(url_for("student.dashboard"))

    return render_template("student/request_form.html")


@student.route("/requests")
@role_required("student")
def my_requests():
    db = get_db()

    requests = db.execute(
        """
        SELECT id, exit_type, departure_date, expected_return_date,
               status, rejection_reason, submitted_at
        FROM exit_requests
        WHERE student_id = ?
        ORDER BY submitted_at DESC
        """,
        (session["user_id"],),
    ).fetchall()

    return render_template("student/requests.html", requests=requests)


@student.route("/requests/<int:request_id>/cancel", methods=["POST"])
@role_required("student")
def cancel_request(request_id):
    success, message = cancel_exit_request(
        student_id=session["user_id"],
        request_id=request_id
    )

    if success:
        log_activity(
            actor_id=session["user_id"],
            action="Request Cancelled",
            details="Student cancelled their exit request.",
            exit_request_id=request_id
        )

    flash(message, "success" if success else "error")

    return redirect(url_for("student.my_requests"))

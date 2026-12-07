
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from app.decorators import role_required
from app.database.db import get_db
from app.services.request_service import (
    approve_exit_request,
    reject_exit_request,
    record_departure,
    record_return
)
from app.services.semester_service import (
    get_all_semesters,
    create_semester,
    activate_semester,
    deactivate_semester
)
from app.services.notification_service import create_notification
from app.services.activity_service import log_activity, get_activity_logs

porter = Blueprint("porter", __name__, url_prefix="/porter")


def notify_student(request_id, message, notification_type):
    db = get_db()

    exit_request = db.execute(
        "SELECT student_id FROM exit_requests WHERE id = ?",
        (request_id,)
    ).fetchone()

    if exit_request:
        create_notification(
            recipient_id=exit_request["student_id"],
            message=message,
            notification_type=notification_type,
            exit_request_id=request_id
        )


@porter.route("/dashboard")
@role_required("porter")
def dashboard():
    db = get_db()

    pending_count = db.execute(
        "SELECT COUNT(*) FROM exit_requests WHERE status = 'pending'"
    ).fetchone()[0]

    active_count = db.execute(
        "SELECT COUNT(*) FROM exit_requests WHERE status = 'exit_taken'"
    ).fetchone()[0]

    overdue_count = db.execute(
        """
        SELECT COUNT(*)
        FROM exit_requests
        WHERE status = 'exit_taken'
          AND expected_return_date IS NOT NULL
          AND date(expected_return_date) < date('now')
        """
    ).fetchone()[0]

    return render_template(
        "porter/dashboard.html",
        pending_count=pending_count,
        active_count=active_count,
        overdue_count=overdue_count
    )


@porter.route("/semesters")
@role_required("porter")
def semesters():
    semester_list = get_all_semesters()

    return render_template(
        "porter/semesters.html",
        semesters=semester_list
    )


@porter.route("/semesters/create", methods=["POST"])
@role_required("porter")
def create_semester_route():
    academic_session = request.form.get("academic_session", "").strip()
    semester_name = request.form.get("semester_name", "").strip()
    start_date = request.form.get("start_date", "").strip()
    end_date = request.form.get("end_date", "").strip()

    success, message = create_semester(
        academic_session,
        semester_name,
        start_date,
        end_date
    )

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.semesters"))


@porter.route("/semesters/<int:semester_id>/activate", methods=["POST"])
@role_required("porter")
def activate_semester_route(semester_id):
    success, message = activate_semester(semester_id)

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.semesters"))


@porter.route("/semesters/<int:semester_id>/deactivate", methods=["POST"])
@role_required("porter")
def deactivate_semester_route(semester_id):
    success, message = deactivate_semester(semester_id)

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.semesters"))


@porter.route("/requests")
@role_required("porter")
def requests():
    db = get_db()

    all_requests = db.execute(
        """
        SELECT
            er.id,
            er.exit_type,
            er.departure_date,
            er.expected_return_date,
            er.emergency_reason,
            er.status,
            er.rejection_reason,
            er.submitted_at,
            u.full_name,
            u.matric_number
        FROM exit_requests AS er
        JOIN users AS u ON er.student_id = u.id
        ORDER BY
            CASE
                WHEN er.status = 'pending' THEN 0
                ELSE 1
            END,
            er.submitted_at DESC
        """
    ).fetchall()

    return render_template(
        "porter/requests.html",
        requests=all_requests
    )


@porter.route("/requests/<int:request_id>/approve", methods=["POST"])
@role_required("porter")
def approve_request(request_id):
    success, message = approve_exit_request(
        request_id=request_id,
        porter_id=session["user_id"]
    )

    if success:
        notify_student(
            request_id,
            "Your exit request has been approved.",
            "request_approved"
        )

        log_activity(
            actor_id=session["user_id"],
            action="Request Approved",
            details="Porter approved the student's exit request.",
            exit_request_id=request_id
        )

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.requests"))


@porter.route("/requests/<int:request_id>/reject", methods=["POST"])
@role_required("porter")
def reject_request(request_id):
    rejection_reason = request.form.get("rejection_reason", "").strip()

    success, message = reject_exit_request(
        request_id=request_id,
        porter_id=session["user_id"],
        rejection_reason=rejection_reason
    )

    if success:
        notify_student(
            request_id,
            f"Your exit request was rejected. Reason: {rejection_reason}",
            "request_rejected"
        )

        log_activity(
            actor_id=session["user_id"],
            action="Request Rejected",
            details=f"Reason: {rejection_reason}",
            exit_request_id=request_id
        )

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.requests"))


@porter.route("/requests/<int:request_id>/departure", methods=["POST"])
@role_required("porter")
def departure_request(request_id):
    success, message = record_departure(
        request_id=request_id,
        porter_id=session["user_id"]
    )

    if success:
        notify_student(
            request_id,
            "Your departure has been recorded by the Porter.",
            "departure_recorded"
        )

        log_activity(
            actor_id=session["user_id"],
            action="Departure Recorded",
            details="Student departure was recorded by the Porter.",
            exit_request_id=request_id
        )

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.requests"))


@porter.route("/requests/<int:request_id>/return", methods=["POST"])
@role_required("porter")
def return_request(request_id):
    success, message = record_return(
        request_id=request_id,
        porter_id=session["user_id"]
    )

    if success:
        notify_student(
            request_id,
            "Your return has been recorded by the Porter.",
            "return_recorded"
        )

        log_activity(
            actor_id=session["user_id"],
            action="Return Recorded",
            details="Student return was recorded by the Porter.",
            exit_request_id=request_id
        )

    flash(message, "success" if success else "error")
    return redirect(url_for("porter.requests"))


@porter.route("/students")
@role_required("porter")
def students():
    db = get_db()

    student_list = db.execute(
        """
        SELECT id, full_name, matric_number, email
        FROM users
        WHERE role = 'student'
        ORDER BY full_name ASC
        """
    ).fetchall()

    return render_template(
        "porter/students.html",
        students=student_list
    )


@porter.route("/students/<int:student_id>")
@role_required("porter")
def student_detail(student_id):
    db = get_db()

    student = db.execute(
        """
        SELECT id, full_name, matric_number, email
        FROM users
        WHERE id = ?
          AND role = 'student'
        """,
        (student_id,)
    ).fetchone()

    if student is None:
        return "Student not found.", 404

    history = db.execute(
        """
        SELECT id, exit_type, departure_date, expected_return_date,
               status, emergency_reason, rejection_reason,
               submitted_at, approved_at, departure_at, returned_at
        FROM exit_requests
        WHERE student_id = ?
        ORDER BY submitted_at DESC
        """,
        (student_id,)
    ).fetchall()

    return render_template(
        "porter/student_detail.html",
        student=student,
        history=history
    )


@porter.route("/active-exits")
@role_required("porter")
def active_exits():
    db = get_db()

    active_list = db.execute(
        """
        SELECT exit_requests.*, users.full_name, users.matric_number
        FROM exit_requests
        JOIN users ON exit_requests.student_id = users.id
        WHERE exit_requests.status = 'exit_taken'
        ORDER BY exit_requests.expected_return_date ASC
        """
    ).fetchall()

    return render_template(
        "porter/active_exits.html",
        active_exits=active_list
    )


@porter.route("/overdue")
@role_required("porter")
def overdue_students():
    db = get_db()

    overdue_list = db.execute(
        """
        SELECT exit_requests.*, users.full_name, users.matric_number
        FROM exit_requests
        JOIN users ON exit_requests.student_id = users.id
        WHERE exit_requests.status = 'exit_taken'
          AND exit_requests.expected_return_date IS NOT NULL
          AND date(exit_requests.expected_return_date) < date('now')
        ORDER BY exit_requests.expected_return_date ASC
        """
    ).fetchall()

    return render_template(
        "porter/overdue.html",
        overdue_students=overdue_list
    )


@porter.route("/activity-log")
@role_required("porter")
def activity_log():
    logs = get_activity_logs()

    return render_template(
        "porter/activity_log.html",
        logs=logs
    )

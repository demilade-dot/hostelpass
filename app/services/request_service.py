
from datetime import date

from app.database.db import get_db
from app.services.allowance_service import get_student_allowance


def validate_exit_request(exit_type, departure_date, expected_return_date, emergency_reason):
    allowed_types = ["day", "extended", "emergency"]

    if exit_type not in allowed_types:
        return False, "Invalid exit type."

    try:
        departure = date.fromisoformat(departure_date)
    except (ValueError, TypeError):
        return False, "Invalid departure date."

    if expected_return_date:
        try:
            expected_return = date.fromisoformat(expected_return_date)
        except (ValueError, TypeError):
            return False, "Invalid expected return date."
    else:
        expected_return = None

    if exit_type == "day":
        if expected_return is None:
            return False, "Day exit requires a return date."

        if expected_return != departure:
            return False, "Day exit must have the same departure and return date."

    elif exit_type == "extended":
        if expected_return is None:
            return False, "Extended exit requires a return date."

        if expected_return <= departure:
            return False, "Extended exit return must be after departure."

    elif exit_type == "emergency":
        if not emergency_reason or not emergency_reason.strip():
            return False, "Emergency exit requires a reason."

        if expected_return and expected_return < departure:
            return False, "Return date cannot be before departure."

    return True, "Exit request is valid."


def create_exit_request(student_id, exit_type, departure_date,
                       expected_return_date=None, emergency_reason=None):

    db = get_db()

    valid, message = validate_exit_request(
        exit_type,
        departure_date,
        expected_return_date,
        emergency_reason
    )

    if not valid:
        return False, message

    semester = db.execute(
        "SELECT id FROM semesters WHERE is_active = 1"
    ).fetchone()

    if semester is None:
        return False, "There is no active semester."

    if exit_type in ["day", "extended"]:
        allowance = get_student_allowance(student_id)

        if allowance["remaining"] <= 0:
            return False, "You have used all your semester exit allowances."

        if allowance["session_remaining"] <= 0:
            return False, "You have used all your academic session exit allowances."

    active_requests = db.execute(
        """
        SELECT departure_date, expected_return_date, exit_type, status
        FROM exit_requests
        WHERE student_id = ?
          AND status IN ('pending', 'approved', 'exit_taken')
        """,
        (student_id,)
    ).fetchall()

    new_departure = date.fromisoformat(departure_date)
    new_return = (
        date.fromisoformat(expected_return_date)
        if expected_return_date
        else None
    )

    for existing in active_requests:
        existing_departure = date.fromisoformat(existing["departure_date"])
        existing_return = (
            date.fromisoformat(existing["expected_return_date"])
            if existing["expected_return_date"]
            else None
        )

        if new_return is None:
            new_return = date.max

        if existing_return is None:
            existing_return = date.max

        if new_departure <= existing_return and existing_departure <= new_return:
            return False, "You already have an overlapping active exit request."

    db.execute(
        """
        INSERT INTO exit_requests (
            student_id,
            semester_id,
            exit_type,
            departure_date,
            expected_return_date,
            emergency_reason,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
        """,
        (
            student_id,
            semester["id"],
            exit_type,
            departure_date,
            expected_return_date,
            emergency_reason.strip() if emergency_reason else None
        )
    )

    db.commit()

    return True, "Exit request submitted successfully."
def cancel_exit_request(student_id, request_id):
    db = get_db()

    exit_request = db.execute(
        """
        SELECT id, status
        FROM exit_requests
        WHERE id = ? AND student_id = ?
        """,
        (request_id, student_id)
    ).fetchone()

    if exit_request is None:
        return False, "Exit request not found."

    if exit_request["status"] not in ["pending", "approved"]:
        return False, "This exit request can no longer be cancelled."

    cursor = db.execute(
        """
        UPDATE exit_requests
        SET status = 'cancelled',
            cancelled_at = CURRENT_TIMESTAMP
        WHERE id = ?
          AND student_id = ?
          AND status IN ('pending', 'approved')
        """,
        (request_id, student_id)
    )

    if cursor.rowcount != 1:
        db.rollback()
        return False, "Cancellation failed. The request may have already changed."

    db.commit()

    return True, "Exit request cancelled successfully."

def approve_exit_request(request_id, porter_id):
    db = get_db()

    exit_request = db.execute(
        """
        SELECT id, status
        FROM exit_requests
        WHERE id = ?
        """,
        (request_id,)
    ).fetchone()

    if exit_request is None:
        return False, "Exit request not found."

    if exit_request["status"] != "pending":
        return False, "Only pending requests can be approved."

    cursor = db.execute(
        """
        UPDATE exit_requests
        SET status = 'approved',
            approved_at = CURRENT_TIMESTAMP,
            approved_by = ?
        WHERE id = ?
          AND status = 'pending'
        """,
        (porter_id, request_id)
    )

    if cursor.rowcount != 1:
        db.rollback()
        return False, "Approval failed. The request may have already changed."

    db.commit()
    return True, "Exit request approved successfully."
def reject_exit_request(request_id, porter_id, rejection_reason):
    db = get_db()

    if not rejection_reason or not rejection_reason.strip():
        return False, "A rejection reason is required."

    exit_request = db.execute(
        """
        SELECT id, status
        FROM exit_requests
        WHERE id = ?
        """,
        (request_id,)
    ).fetchone()

    if exit_request is None:
        return False, "Exit request not found."

    if exit_request["status"] != "pending":
        return False, "Only pending requests can be rejected."

    cursor = db.execute(
        """
        UPDATE exit_requests
        SET status = 'rejected',
            rejection_reason = ?
        WHERE id = ?
          AND status = 'pending'
        """,
        (rejection_reason.strip(), request_id)
    )

    if cursor.rowcount != 1:
        db.rollback()
        return False, "Rejection failed. The request may have already changed."

    db.commit()
    return True, "Exit request rejected successfully."
def record_departure(request_id, porter_id):
    db = get_db()

    exit_request = db.execute(
        """
        SELECT id, status, departure_at
        FROM exit_requests
        WHERE id = ?
        """,
        (request_id,)
    ).fetchone()

    if exit_request is None:
        return False, "Exit request not found."

    if exit_request["status"] != "approved":
        return False, "Only approved requests can have departure recorded."

    if exit_request["departure_at"] is not None:
        return False, "Departure has already been recorded."

    cursor = db.execute(
        """
        UPDATE exit_requests
        SET status = 'exit_taken',
            departure_at = CURRENT_TIMESTAMP,
            departure_recorded_by = ?
        WHERE id = ?
          AND status = 'approved'
          AND departure_at IS NULL
        """,
        (porter_id, request_id)
    )

    if cursor.rowcount != 1:
        db.rollback()
        return False, "Departure recording failed. The request may have already changed."

    db.commit()
    return True, "Student departure recorded successfully."
def record_return(request_id, porter_id):
    db = get_db()

    exit_request = db.execute(
        """
        SELECT id, status, returned_at
        FROM exit_requests
        WHERE id = ?
        """,
        (request_id,)
    ).fetchone()

    if exit_request is None:
        return False, "Exit request not found."

    if exit_request["status"] != "exit_taken":
        return False, "Only students who have exited can be marked as returned."

    if exit_request["returned_at"] is not None:
        return False, "Return has already been recorded."

    cursor = db.execute(
        """
        UPDATE exit_requests
        SET status = 'returned',
            returned_at = CURRENT_TIMESTAMP,
            return_recorded_by = ?
        WHERE id = ?
          AND status = 'exit_taken'
          AND returned_at IS NULL
        """,
        (porter_id, request_id)
    )

    if cursor.rowcount != 1:
        db.rollback()
        return False, "Return recording failed. The request may have already changed."

    db.commit()
    return True, "Student return recorded successfully."

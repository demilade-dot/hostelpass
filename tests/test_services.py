
import pytest
from werkzeug.security import generate_password_hash

from config import Config
from app import create_app
from app.database.db import get_db

from app.services.request_service import (
    validate_exit_request,
    create_exit_request,
    cancel_exit_request,
    approve_exit_request,
    reject_exit_request,
    record_departure,
    record_return,
)

from app.services.allowance_service import get_student_allowance


@pytest.fixture
def app(tmp_path, monkeypatch):
    test_db = tmp_path / "test_services.db"
    monkeypatch.setattr(Config, "DATABASE", test_db)

    app = create_app()
    app.config["TESTING"] = True

    yield app


@pytest.fixture
def service_data(app):
    with app.app_context():
        db = get_db()

        student = db.execute(
            """
            INSERT INTO users (
                full_name, matric_number, email, password_hash, role
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "Test Student",
                "TEST001",
                "student@example.com",
                generate_password_hash("Password123"),
                "student",
            ),
        ).lastrowid

        porter = db.execute(
            """
            INSERT INTO users (
                full_name, matric_number, email, password_hash, role
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "Test Porter",
                "PORTER001",
                "porter@example.com",
                generate_password_hash("Password123"),
                "porter",
            ),
        ).lastrowid

        semester = db.execute(
            """
            INSERT INTO semesters (
                academic_session, semester_name,
                start_date, end_date, is_active
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "2026/2027",
                "First Semester",
                "2026-09-01",
                "2027-01-31",
                1,
            ),
        ).lastrowid

        db.commit()

        return {
            "student_id": student,
            "porter_id": porter,
            "semester_id": semester,
        }


def insert_request(
    app,
    student_id,
    semester_id,
    exit_type="day",
    departure="2026-12-10",
    expected_return="2026-12-10",
    status="pending",
    departure_at=None,
):
    with app.app_context():
        db = get_db()

        request_id = db.execute(
            """
            INSERT INTO exit_requests (
                student_id, semester_id, exit_type,
                departure_date, expected_return_date,
                status, departure_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                semester_id,
                exit_type,
                departure,
                expected_return,
                status,
                departure_at,
            ),
        ).lastrowid

        db.commit()
        return request_id


# -------------------------
# Validation tests
# -------------------------

@pytest.mark.parametrize(
    "exit_type,departure,return_date,reason",
    [
        ("day", "2026-12-10", "2026-12-10", None),
        ("extended", "2026-12-10", "2026-12-12", None),
        ("emergency", "2026-12-10", None, "Medical emergency"),
        ("emergency", "2026-12-10", "2026-12-12", "Family emergency"),
    ],
)
def test_valid_exit_requests(exit_type, departure, return_date, reason):
    valid, message = validate_exit_request(
        exit_type, departure, return_date, reason
    )

    assert valid is True
    assert message == "Exit request is valid."


def test_invalid_exit_type():
    valid, message = validate_exit_request(
        "invalid", "2026-12-10", "2026-12-10", None
    )

    assert valid is False
    assert message == "Invalid exit type."


def test_invalid_departure_date():
    valid, message = validate_exit_request(
        "day", "not-a-date", "2026-12-10", None
    )

    assert valid is False
    assert message == "Invalid departure date."


def test_day_exit_requires_return_date():
    valid, message = validate_exit_request(
        "day", "2026-12-10", None, None
    )

    assert valid is False
    assert message == "Day exit requires a return date."


def test_day_exit_dates_must_match():
    valid, message = validate_exit_request(
        "day", "2026-12-10", "2026-12-11", None
    )

    assert valid is False
    assert message == "Day exit must have the same departure and return date."


def test_extended_exit_requires_return_date():
    valid, message = validate_exit_request(
        "extended", "2026-12-10", None, None
    )

    assert valid is False
    assert message == "Extended exit requires a return date."


def test_extended_return_must_be_after_departure():
    valid, message = validate_exit_request(
        "extended", "2026-12-10", "2026-12-10", None
    )

    assert valid is False
    assert message == "Extended exit return must be after departure."


def test_emergency_exit_requires_reason():
    valid, message = validate_exit_request(
        "emergency", "2026-12-10", None, "   "
    )

    assert valid is False
    assert message == "Emergency exit requires a reason."


def test_emergency_return_cannot_precede_departure():
    valid, message = validate_exit_request(
        "emergency", "2026-12-10", "2026-12-09", "Urgent matter"
    )

    assert valid is False
    assert message == "Return date cannot be before departure."


# -------------------------
# Allowance tests
# -------------------------

def test_allowance_defaults_without_active_semester(app, service_data):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE semesters SET is_active = 0")
        db.commit()

        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["semester"] is None
        assert allowance["used"] == 0
        assert allowance["remaining"] == 3
        assert allowance["session_used"] == 0
        assert allowance["session_remaining"] == 6


def test_allowance_starts_at_three_and_six(app, service_data):
    with app.app_context():
        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["used"] == 0
        assert allowance["remaining"] == 3
        assert allowance["session_used"] == 0
        assert allowance["session_remaining"] == 6


def test_allowance_counts_only_recorded_regular_departures(app, service_data):
    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="pending",
    )

    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="approved",
    )

    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="exit_taken",
        departure_at="2026-12-10 10:00:00",
    )

    with app.app_context():
        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["used"] == 1
        assert allowance["remaining"] == 2
        assert allowance["session_used"] == 1
        assert allowance["session_remaining"] == 5


def test_allowance_does_not_count_emergency_exits(app, service_data):
    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        exit_type="emergency",
        status="exit_taken",
        departure_at="2026-12-10 10:00:00",
    )

    with app.app_context():
        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["used"] == 0
        assert allowance["remaining"] == 3
        assert allowance["session_used"] == 0
        assert allowance["session_remaining"] == 6


def test_session_allowance_counts_previous_semester(app, service_data):
    with app.app_context():
        db = get_db()

        previous_semester = db.execute(
            """
            INSERT INTO semesters (
                academic_session, semester_name,
                start_date, end_date, is_active
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "2026/2027",
                "Second Semester",
                "2027-02-01",
                "2027-06-30",
                0,
            ),
        ).lastrowid

        db.commit()

    for i in range(3):
        insert_request(
            app,
            service_data["student_id"],
            previous_semester,
            departure=f"2027-02-{10 + i}",
            expected_return=f"2027-02-{10 + i}",
            status="returned",
            departure_at="2027-02-10 10:00:00",
        )

    with app.app_context():
        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["used"] == 0
        assert allowance["remaining"] == 3
        assert allowance["session_used"] == 3
        assert allowance["session_remaining"] == 3


# -------------------------
# Create request tests
# -------------------------

def test_create_day_exit_request(app, service_data):
    with app.app_context():
        success, message = create_exit_request(
            service_data["student_id"],
            "day",
            "2026-12-15",
            "2026-12-15",
        )

        assert success is True
        assert message == "Exit request submitted successfully."

        request = get_db().execute(
            "SELECT * FROM exit_requests WHERE student_id = ?",
            (service_data["student_id"],),
        ).fetchone()

        assert request is not None
        assert request["status"] == "pending"
        assert request["exit_type"] == "day"


def test_create_request_fails_without_active_semester(app, service_data):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE semesters SET is_active = 0")
        db.commit()

        success, message = create_exit_request(
            service_data["student_id"],
            "day",
            "2026-12-15",
            "2026-12-15",
        )

        assert success is False
        assert message == "There is no active semester."


def test_emergency_request_does_not_consume_allowance(app, service_data):
    with app.app_context():
        success, message = create_exit_request(
            service_data["student_id"],
            "emergency",
            "2026-12-15",
            None,
            "Urgent family matter",
        )

        assert success is True

        allowance = get_student_allowance(service_data["student_id"])

        assert allowance["remaining"] == 3
        assert allowance["session_remaining"] == 6


def test_overlapping_requests_are_rejected(app, service_data):
    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        departure="2026-12-10",
        expected_return="2026-12-12",
        status="pending",
    )

    with app.app_context():
        success, message = create_exit_request(
            service_data["student_id"],
            "day",
            "2026-12-11",
            "2026-12-11",
        )

        assert success is False
        assert message == "You already have an overlapping active exit request."


def test_non_overlapping_requests_are_allowed(app, service_data):
    insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        departure="2026-12-10",
        expected_return="2026-12-10",
        status="cancelled",
    )

    with app.app_context():
        success, message = create_exit_request(
            service_data["student_id"],
            "day",
            "2026-12-15",
            "2026-12-15",
        )

        assert success is True
        assert message == "Exit request submitted successfully."


# -------------------------
# Cancellation tests
# -------------------------

def test_cancel_pending_request(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="pending",
    )

    with app.app_context():
        success, message = cancel_exit_request(
            service_data["student_id"], request_id
        )

        assert success is True
        assert message == "Exit request cancelled successfully."

        request = get_db().execute(
            "SELECT status, cancelled_at FROM exit_requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        assert request["status"] == "cancelled"
        assert request["cancelled_at"] is not None


def test_cancel_request_rejects_wrong_student(app, service_data):
    other_student = None

    with app.app_context():
        db = get_db()

        other_student = db.execute(
            """
            INSERT INTO users (
                full_name, matric_number, email, password_hash, role
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "Other Student",
                "OTHER001",
                "other@example.com",
                generate_password_hash("Password123"),
                "student",
            ),
        ).lastrowid

        db.commit()

        request_id = insert_request(
            app,
            service_data["student_id"],
            service_data["semester_id"],
        )

        success, message = cancel_exit_request(other_student, request_id)

        assert success is False
        assert message == "Exit request not found."


def test_cancel_returned_request_is_rejected(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="returned",
    )

    with app.app_context():
        success, message = cancel_exit_request(
            service_data["student_id"], request_id
        )

        assert success is False
        assert message == "This exit request can no longer be cancelled."


# -------------------------
# Approval and rejection
# -------------------------

def test_approve_pending_request(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
    )

    with app.app_context():
        success, message = approve_exit_request(
            request_id, service_data["porter_id"]
        )

        assert success is True
        assert message == "Exit request approved successfully."

        request = get_db().execute(
            "SELECT status, approved_by, approved_at FROM exit_requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        assert request["status"] == "approved"
        assert request["approved_by"] == service_data["porter_id"]
        assert request["approved_at"] is not None


def test_approve_non_pending_request_fails(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="approved",
    )

    with app.app_context():
        success, message = approve_exit_request(
            request_id, service_data["porter_id"]
        )

        assert success is False
        assert message == "Only pending requests can be approved."


def test_reject_pending_request(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
    )

    with app.app_context():
        success, message = reject_exit_request(
            request_id, service_data["porter_id"], "Incomplete information"
        )

        assert success is True
        assert message == "Exit request rejected successfully."

        request = get_db().execute(
            "SELECT status, rejection_reason FROM exit_requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        assert request["status"] == "rejected"
        assert request["rejection_reason"] == "Incomplete information"


def test_rejection_requires_reason(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
    )

    with app.app_context():
        success, message = reject_exit_request(
            request_id, service_data["porter_id"], "   "
        )

        assert success is False
        assert message == "A rejection reason is required."


# -------------------------
# Departure and return
# -------------------------

def test_record_departure_after_approval(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="approved",
    )

    with app.app_context():
        success, message = record_departure(
            request_id, service_data["porter_id"]
        )

        assert success is True
        assert message == "Student departure recorded successfully."

        request = get_db().execute(
            "SELECT status, departure_at, departure_recorded_by FROM exit_requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        assert request["status"] == "exit_taken"
        assert request["departure_at"] is not None
        assert request["departure_recorded_by"] == service_data["porter_id"]


def test_departure_requires_approval(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="pending",
    )

    with app.app_context():
        success, message = record_departure(
            request_id, service_data["porter_id"]
        )

        assert success is False
        assert message == "Only approved requests can have departure recorded."


def test_record_return_after_departure(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="exit_taken",
        departure_at="2026-12-10 10:00:00",
    )

    with app.app_context():
        success, message = record_return(
            request_id, service_data["porter_id"]
        )

        assert success is True
        assert message == "Student return recorded successfully."

        request = get_db().execute(
            "SELECT status, returned_at, return_recorded_by FROM exit_requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        assert request["status"] == "returned"
        assert request["returned_at"] is not None
        assert request["return_recorded_by"] == service_data["porter_id"]


def test_return_requires_recorded_departure(app, service_data):
    request_id = insert_request(
        app,
        service_data["student_id"],
        service_data["semester_id"],
        status="approved",
    )

    with app.app_context():
        success, message = record_return(
            request_id, service_data["porter_id"]
        )

        assert success is False
        assert message == "Only students who have exited can be marked as returned."

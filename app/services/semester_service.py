from datetime import date

from app.database.db import get_db


def validate_dates(start_date, end_date):
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except (ValueError, TypeError):
        return False, "Dates must be valid and use YYYY-MM-DD format."

    if end < start:
        return False, "End date cannot be before start date."

    return True, "Dates are valid."


def create_semester(academic_session, semester_name, start_date, end_date):
    db = get_db()

    if not all([academic_session, semester_name, start_date, end_date]):
        return False, "All semester fields are required."

    valid, message = validate_dates(start_date, end_date)

    if not valid:
        return False, message

    existing = db.execute(
        """
        SELECT id, semester_name, start_date, end_date
        FROM semesters
        WHERE academic_session = ?
          AND semester_name = ?
        """,
        (academic_session.strip(), semester_name.strip())
    ).fetchone()

    if existing:
        return False, "This semester already exists for that academic session."

    overlap = db.execute(
        """
        SELECT id
        FROM semesters
        WHERE start_date <= ?
          AND end_date >= ?
        """,
        (end_date, start_date)
    ).fetchone()

    if overlap:
        return False, "These dates overlap with an existing semester."

    db.execute(
        """
        INSERT INTO semesters (
            academic_session,
            semester_name,
            start_date,
            end_date,
            is_active
        )
        VALUES (?, ?, ?, ?, 0)
        """,
        (
            academic_session.strip(),
            semester_name.strip(),
            start_date,
            end_date
        )
    )

    db.commit()

    return True, "Semester created successfully."


def activate_semester(semester_id):
    db = get_db()

    semester = db.execute(
        "SELECT id FROM semesters WHERE id = ?",
        (semester_id,)
    ).fetchone()

    if semester is None:
        return False, "Semester not found."

    try:
        db.execute("UPDATE semesters SET is_active = 0 WHERE is_active = 1")
        db.execute(
            "UPDATE semesters SET is_active = 1 WHERE id = ?",
            (semester_id,)
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return True, "Semester activated successfully."


def deactivate_semester(semester_id):
    db = get_db()

    semester = db.execute(
        "SELECT id, is_active FROM semesters WHERE id = ?",
        (semester_id,)
    ).fetchone()

    if semester is None:
        return False, "Semester not found."

    if not semester["is_active"]:
        return False, "This semester is already inactive."

    db.execute(
        "UPDATE semesters SET is_active = 0 WHERE id = ?",
        (semester_id,)
    )

    db.commit()

    return True, "Semester deactivated successfully."


def get_all_semesters():
    db = get_db()

    return db.execute(
        """
        SELECT *
        FROM semesters
        ORDER BY start_date DESC
        """
    ).fetchall()
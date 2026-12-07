from app.database.db import get_db


SEMESTER_ALLOWANCE = 3
SESSION_ALLOWANCE = 6


def get_student_allowance(student_id):
    db = get_db()

    semester = db.execute(
        """
        SELECT id, academic_session, semester_name, start_date, end_date
        FROM semesters
        WHERE is_active = 1
        """
    ).fetchone()

    if semester is None:
        return {
            "semester": None,
            "used": 0,
            "remaining": SEMESTER_ALLOWANCE,
            "session_used": 0,
            "session_remaining": SESSION_ALLOWANCE
        }

    semester_used = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM exit_requests
        WHERE student_id = ?
          AND semester_id = ?
          AND exit_type IN ('day', 'extended')
          AND departure_at IS NOT NULL
        """,
        (student_id, semester["id"])
    ).fetchone()["total"]

    session_used = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM exit_requests AS er
        JOIN semesters AS s ON er.semester_id = s.id
        WHERE er.student_id = ?
          AND s.academic_session = ?
          AND er.exit_type IN ('day', 'extended')
          AND er.departure_at IS NOT NULL
        """,
        (student_id, semester["academic_session"])
    ).fetchone()["total"]

    return {
        "semester": semester,
        "used": semester_used,
        "remaining": max(SEMESTER_ALLOWANCE - semester_used, 0),
        "session_used": session_used,
        "session_remaining": max(SESSION_ALLOWANCE - session_used, 0)
    }

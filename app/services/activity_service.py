from app.database.db import get_db


def log_activity(actor_id, action, details=None, exit_request_id=None):
    db = get_db()

    db.execute(
        """
        INSERT INTO activity_logs (
            actor_id,
            exit_request_id,
            action,
            details
        )
        VALUES (?, ?, ?, ?)
        """,
        (actor_id, exit_request_id, action, details)
    )

    db.commit()


def get_activity_logs():
    db = get_db()

    return db.execute(
        """
        SELECT
            activity_logs.*,
            users.full_name,
            users.role
        FROM activity_logs
        LEFT JOIN users ON activity_logs.actor_id = users.id
        ORDER BY activity_logs.created_at DESC
        """
    ).fetchall()


from app.database.db import get_db


def create_notification(recipient_id, message, notification_type, exit_request_id=None):
    db = get_db()

    db.execute(
        """
        INSERT INTO notifications (
            recipient_id,
            exit_request_id,
            type,
            message
        )
        VALUES (?, ?, ?, ?)
        """,
        (recipient_id, exit_request_id, notification_type, message)
    )

    db.commit()


def get_user_notifications(user_id):
    db = get_db()

    return db.execute(
        """
        SELECT notifications.*, exit_requests.exit_type, exit_requests.status
        FROM notifications
        LEFT JOIN exit_requests
            ON notifications.exit_request_id = exit_requests.id
        WHERE notifications.recipient_id = ?
        ORDER BY notifications.created_at DESC
        """,
        (user_id,)
    ).fetchall()


def get_unread_count(user_id):
    db = get_db()

    return db.execute(
        """
        SELECT COUNT(*)
        FROM notifications
        WHERE recipient_id = ?
          AND is_read = 0
        """,
        (user_id,)
    ).fetchone()[0]


def mark_notification_read(user_id, notification_id):
    db = get_db()

    db.execute(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE id = ?
          AND recipient_id = ?
        """,
        (notification_id, user_id)
    )

    db.commit()


def mark_all_notifications_read(user_id):
    db = get_db()

    db.execute(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE recipient_id = ?
          AND is_read = 0
        """,
        (user_id,)
    )

    db.commit()

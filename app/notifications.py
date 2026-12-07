
from flask import Blueprint, render_template, session, redirect, url_for, flash

from app.decorators import login_required
from app.services.notification_service import (
    get_user_notifications,
    get_unread_count,
    mark_notification_read,
    mark_all_notifications_read,
)

notifications = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications.route("/")
@login_required
def index():
    user_id = session["user_id"]

    notification_list = get_user_notifications(user_id)
    unread_count = get_unread_count(user_id)

    if session.get("role") == "porter":
        dashboard_url = url_for("porter.dashboard")
    else:
        dashboard_url = url_for("student.dashboard")

    return render_template(
        "notifications.html",
        notifications=notification_list,
        unread_count=unread_count,
        dashboard_url=dashboard_url,
    )


@notifications.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id):
    mark_notification_read(
        user_id=session["user_id"],
        notification_id=notification_id,
    )

    return redirect(url_for("notifications.index"))


@notifications.route("/read-all", methods=["POST"])
@login_required
def read_all():
    mark_all_notifications_read(session["user_id"])

    flash("All notifications marked as read.", "success")

    return redirect(url_for("notifications.index"))

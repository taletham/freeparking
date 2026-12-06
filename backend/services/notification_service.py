#notifications (class diagram: Notification, NotificationPreference; DFD process 5.0).
#every notification is saved to the user's in-app inbox (the bell in the app), and also sent to the
#third-party push service if one is set up (FREEPARKING_PUSH_WEBHOOK, see push_service.py).
#users only get the kinds they turned on in their notification settings.
#
#  lot_full  one of your usual lots (one you checked in at in the last 30 days) is almost full
#  events    an administrator added an event that affects parking
#  rewards   an administrator added a new reward

from datetime import datetime, timedelta

from backend.repositories import check_in_repository, notification_repository, user_repository
from backend.services import push_service
from data.constants import ALMOST_FULL #a lot is "almost full" when less than 20% of its spaces are open

USUAL_LOT_DAYS = 30          #a lot you checked in at in the last 30 days is one of your usual lots
LOT_FULL_REPEAT_HOURS = 3    #at most one alert per lot per user every 3 hours
INBOX_SIZE = 50


def _now_text():
    return datetime.now().isoformat(timespec="seconds")


def notify(db, user_ids, notification_type, message, lot_id=None):
    #saves the notification for each user who wants this kind (doesn't commit - the caller does)
    sent_time = _now_text()
    recipients = user_repository.ids_wanting(db, notification_type, user_ids)

    for user_id in recipients:
        notification_repository.add(db, user_id, notification_type, message, sent_time, lot_id)

    push_service.send(db, recipients, notification_type, message)
    return recipients


def notify_everyone(db, notification_type, message):
    return notify(db, None, notification_type, message)


def lot_count_changed(db, lot, old_available, new_available):
    #called whenever a lot's live count changes. alerts regulars when it crosses into "almost full"
    total = lot["total"] or 1
    was_full = old_available / total < ALMOST_FULL
    is_full = new_available / total < ALMOST_FULL

    if was_full or not is_full:
        return

    now = datetime.now()
    since_usual = (now - timedelta(days=USUAL_LOT_DAYS)).isoformat(timespec="seconds")
    since_repeat = (now - timedelta(hours=LOT_FULL_REPEAT_HOURS)).isoformat(timespec="seconds")

    regulars = [
        user_id
        for user_id in check_in_repository.regular_user_ids(db, lot["id"], since_usual)
        if not notification_repository.sent_lot_full_since(db, user_id, lot["id"], since_repeat)
    ]

    if regulars:
        notify(db, regulars, "lot_full",
               f"{lot['name']} is almost full ({new_available} spaces left).", lot_id=lot["id"])


#----- the user's inbox -----

def to_api_notification(notification):
    return {
        "id": notification["id"],
        "type": notification["type"],
        "message": notification["message"],
        "lot_id": notification["lot_id"],
        "sent_time": notification["sent_time"],
        "read": bool(notification["read"]),
    }


def get_notifications(db, user):
    return {
        "unread": notification_repository.unread_count(db, user["id"]),
        "notifications": [
            to_api_notification(notification)
            for notification in notification_repository.list_for_user(db, user["id"], INBOX_SIZE)
        ],
    }


def mark_all_read(db, user):
    notification_repository.mark_all_read(db, user["id"])
    db.commit()
    return get_notifications(db, user)

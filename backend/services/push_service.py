#third-party push notifications (ADR 5.4: use third-party notification services).
#the in-app inbox always works. to ALSO push notifications to phones, set FREEPARKING_PUSH_WEBHOOK to
#the URL of a push service (for example a Firebase Cloud Messaging relay or an ntfy.sh topic).
#each notification is POSTed there as JSON:
#   {"type": "events", "message": "...", "recipients": [{"user_id": 1, "username": "demo", "email": "..."}]}
#sending happens on a background thread, so a slow or broken push service never slows down the app

import json
import threading
from urllib.request import Request, urlopen

from backend import config


def send(db, user_ids, notification_type, message):
    if not config.PUSH_WEBHOOK_URL or not user_ids:
        return

    placeholders = ",".join("?" * len(user_ids))
    recipients = [
        {"user_id": row["id"], "username": row["username"], "email": row["email"]}
        for row in db.execute(f"SELECT id, username, email FROM users WHERE id IN ({placeholders})", list(user_ids))
    ]

    body = json.dumps({"type": notification_type, "message": message, "recipients": recipients}).encode("utf-8")
    threading.Thread(target=_post, args=(config.PUSH_WEBHOOK_URL, body), daemon=True).start()


def _post(url, body):
    try:
        request = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        urlopen(request, timeout=10).close()
    except Exception as error: #the push service being down must never break anything else
        print(f"[push] couldn't send a notification: {error}")

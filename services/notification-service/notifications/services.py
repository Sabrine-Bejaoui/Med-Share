import logging
import uuid
from datetime import datetime, timezone

from cassandra.cqlengine import connection
from cassandra.cqlengine.query import LWTException
from django.conf import settings
from rest_framework.exceptions import NotFound

from . import rules
from .models import Notification, NotificationUnread, ProcessedEvent

logger = logging.getLogger(__name__)


def _counter(user_id, delta: int) -> None:
    op = "+" if delta >= 0 else "-"
    connection.execute(
        f"UPDATE {settings.CASSANDRA_KEYSPACE}.notification_unread SET unread = unread {op} %s WHERE user_id = %s",
        (abs(delta), user_id),
    )


def handle_event(event: dict) -> int:
    """Crée les notifications d'un événement. Idempotent : un événement rejoué est ignoré."""
    try:
        ProcessedEvent.if_not_exists().create(event_id=event["event_id"], processed_at=datetime.now(timezone.utc))
    except LWTException:
        return 0
    created = 0
    for n in rules.build(event):
        if not n.get("user_id"):
            continue
        user_id = uuid.UUID(str(n["user_id"]))
        Notification.create(
            user_id=user_id, notification_id=uuid.uuid1(), type=n["type"], title=n["title"],
            body=n.get("body") or "", link=n.get("link") or "", is_read=False,
            event_id=event["event_id"], created_at=datetime.now(timezone.utc),
        )
        _counter(user_id, 1)
        created += 1
    return created


def list_for(user_id, limit: int = 30) -> list:
    return list(Notification.objects(user_id=user_id).limit(min(limit, 100)))


def unread_count(user_id) -> int:
    row = NotificationUnread.objects(user_id=user_id).first()
    return max(row.unread or 0, 0) if row else 0


def mark_read(user_id, notification_id) -> Notification:
    n = Notification.objects(user_id=user_id, notification_id=notification_id).first()
    if n is None:  # inclut le cas d'une notification appartenant à un autre utilisateur
        raise NotFound("Notification introuvable.")
    if not n.is_read:
        Notification.objects(user_id=user_id, notification_id=notification_id).update(is_read=True)
        _counter(user_id, -1)
        n.is_read = True
    return n


def mark_all_read(user_id) -> int:
    count = 0
    for n in Notification.objects(user_id=user_id).limit(500):
        if not n.is_read:
            Notification.objects(user_id=user_id, notification_id=n.notification_id).update(is_read=True)
            count += 1
    current = unread_count(user_id)
    if current:
        _counter(user_id, -current)
    return count

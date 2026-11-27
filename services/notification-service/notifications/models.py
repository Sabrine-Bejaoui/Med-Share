"""Modèles Cassandra du keyspace medshare_notifications.

  - notifications_by_user : boîte de notifications d'un utilisateur, la plus récente d'abord
  - notification_unread   : compteur de non lues (table counter)
  - processed_events      : événements RabbitMQ déjà traités (idempotence du consommateur)
"""
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


class Notification(Model):
    __table_name__ = "notifications_by_user"
    user_id = columns.UUID(partition_key=True)
    notification_id = columns.TimeUUID(primary_key=True, clustering_order="DESC")
    type = columns.Text()
    title = columns.Text()
    body = columns.Text()
    link = columns.Text()
    is_read = columns.Boolean(default=False)
    event_id = columns.Text()
    created_at = columns.DateTime()


class NotificationUnread(Model):
    __table_name__ = "notification_unread"
    user_id = columns.UUID(primary_key=True)
    unread = columns.Counter()


class ProcessedEvent(Model):
    __table_name__ = "processed_events"
    event_id = columns.Text(primary_key=True)
    processed_at = columns.DateTime()


ALL_MODELS = [Notification, NotificationUnread, ProcessedEvent]

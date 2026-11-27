"""Historique immuable des opérations (keyspace medshare_audit).

Les événements ne sont jamais modifiés ni supprimés par l'API.
  - events              : un événement par id (déduplication : un message reçu deux fois n'est stocké qu'une fois)
  - events_by_day       : journal d'une journée (administrateur, pharmacien)
  - events_by_resource  : historique d'un médicament, d'un équipement, d'une demande, d'un compte
  - events_by_actor     : actions réalisées par un utilisateur
"""
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


class _EventData(Model):
    __abstract__ = True

    type = columns.Text()
    actor_id = columns.Text()
    actor_roles = columns.List(columns.Text)
    resource_type = columns.Text()
    resource_id = columns.Text()
    data = columns.Text()          # JSON


class Event(_EventData):
    __table_name__ = "events"
    event_id = columns.Text(primary_key=True)
    occurred_at = columns.DateTime()


class EventByDay(_EventData):
    __table_name__ = "events_by_day"
    day = columns.Text(partition_key=True)
    occurred_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    event_id = columns.Text(primary_key=True)


class EventByResource(_EventData):
    __table_name__ = "events_by_resource"
    key = columns.Text(partition_key=True)
    occurred_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    event_id = columns.Text(primary_key=True)


class EventByActor(_EventData):
    __table_name__ = "events_by_actor"
    key = columns.Text(partition_key=True)
    occurred_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    event_id = columns.Text(primary_key=True)


ALL_MODELS = [Event, EventByDay, EventByResource, EventByActor]

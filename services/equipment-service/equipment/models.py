"""Modèles Cassandra du keyspace medshare_equipment (une table par requête)."""
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


class Equipment(Model):
    __table_name__ = "equipment"

    id = columns.UUID(primary_key=True)
    donor_id = columns.UUID(required=True)
    title = columns.Text(required=True)
    category = columns.Text(required=True)
    condition = columns.Text(required=True)
    description = columns.Text()
    governorate = columns.Text(required=True)
    photo = columns.Text(required=True)           # photo principale
    photos = columns.List(columns.Text)           # toutes les photos (6 max)
    status = columns.Text(required=True)
    availability = columns.Text()                 # AVAILABLE | RESERVED | DONATED | WITHDRAWN
    removed_by = columns.UUID()
    removed_reason = columns.Text()
    created_at = columns.DateTime(required=True)
    updated_at = columns.DateTime(required=True)


class _Summary(Model):
    __abstract__ = True

    title = columns.Text()
    category = columns.Text()
    condition = columns.Text()
    governorate = columns.Text()
    photo = columns.Text()
    photos = columns.List(columns.Text)
    availability = columns.Text()


class EquipmentByStatus(_Summary):
    __table_name__ = "equipment_by_status"

    status = columns.Text(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)
    donor_id = columns.UUID()


class EquipmentByDonor(_Summary):
    __table_name__ = "equipment_by_donor"

    donor_id = columns.UUID(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)
    status = columns.Text()
    removed_reason = columns.Text()


ALL_MODELS = [Equipment, EquipmentByStatus, EquipmentByDonor]

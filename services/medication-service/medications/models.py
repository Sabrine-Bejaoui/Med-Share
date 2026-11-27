"""Modèles Cassandra du keyspace medshare_medications (une table par requête).

  - medications            : fiche complète, lue par id
  - medications_by_status  : file du pharmacien (SOUMIS) et catalogue (VALIDE)
  - medications_by_donor   : « mes dons » côté donateur

Les deux dernières sont des copies résumées (dénormalisation), mises à jour
à chaque changement de statut par services._transition().
"""
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


class Medication(Model):
    __table_name__ = "medications"

    id = columns.UUID(primary_key=True)
    donor_id = columns.UUID(required=True)

    # Déclaration du donateur
    name = columns.Text(required=True)            # nom commercial
    dci = columns.Text(required=True)             # dénomination commune internationale
    dosage = columns.Text(required=True)
    form = columns.Text(required=True)
    quantity = columns.Integer(required=True)     # nombre de boîtes
    lot_number = columns.Text(required=True)
    expiry_date = columns.Date(required=True)
    packaging_intact = columns.Boolean(required=True)
    requires_cold_chain = columns.Boolean(required=True)
    governorate = columns.Text(required=True)
    description = columns.Text()
    photo = columns.Text(required=True)           # photo principale (chemin relatif dans MEDIA_ROOT)
    photos = columns.List(columns.Text)           # toutes les photos, la principale en premier (6 max)

    status = columns.Text(required=True)            # cycle de vie technique (SOUMIS, VALIDE, RESERVE…)
    verification_status = columns.Text()            # PENDING | APPROVED | REJECTED (pharmacien)
    availability = columns.Text()                   # UNAVAILABLE | AVAILABLE | RESERVED | DONATED | WITHDRAWN | EXPIRED
    donor_name = columns.Text()                     # affiché au pharmacien dans la file de vérification

    # Décision du pharmacien (jamais automatique)
    reviewed_by = columns.UUID()
    reviewed_at = columns.DateTime()
    review_checks = columns.Map(columns.Text, columns.Boolean)
    review_note = columns.Text()
    requires_prescription = columns.Boolean()
    rejection_code = columns.Text()
    rejection_reason = columns.Text()

    withdrawn_at = columns.DateTime()
    created_at = columns.DateTime(required=True)
    updated_at = columns.DateTime(required=True)


class _Summary(Model):
    """Colonnes communes aux tables résumées."""
    __abstract__ = True

    name = columns.Text()
    dci = columns.Text()
    dosage = columns.Text()
    form = columns.Text()
    quantity = columns.Integer()
    expiry_date = columns.Date()
    governorate = columns.Text()
    photo = columns.Text()
    photos = columns.List(columns.Text)
    requires_prescription = columns.Boolean()
    verification_status = columns.Text()
    availability = columns.Text()
    donor_name = columns.Text()


class MedicationByStatus(_Summary):
    __table_name__ = "medications_by_status"

    status = columns.Text(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)
    donor_id = columns.UUID()


class MedicationByDonor(_Summary):
    __table_name__ = "medications_by_donor"

    donor_id = columns.UUID(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)
    status = columns.Text()
    rejection_reason = columns.Text()


ALL_MODELS = [Medication, MedicationByStatus, MedicationByDonor]

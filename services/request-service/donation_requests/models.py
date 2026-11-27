"""Modèles Cassandra du keyspace medshare_requests.

  - requests                  : fiche complète d'une demande
  - requests_by_beneficiary   : « mes demandes »
  - requests_by_donor         : demandes reçues sur mes dons
  - requests_by_resource      : demandes d'une ressource (doublons, refus automatique)
  - requests_by_queue         : file par (type, statut), ex. "medication:EN_ATTENTE" pour le pharmacien

Les tables d'index ne contiennent que des clés : on relit ensuite `requests` par id.
"""
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


class Status:
    EN_ATTENTE = "EN_ATTENTE"
    APPROUVEE = "APPROUVEE"
    REFUSEE = "REFUSEE"
    ANNULEE = "ANNULEE"
    REMISE_CONFIRMEE = "REMISE_CONFIRMEE"

    ALL = (EN_ATTENTE, APPROUVEE, REFUSEE, ANNULEE, REMISE_CONFIRMEE)
    ACTIVE = (EN_ATTENTE, APPROUVEE)


class DonationRequest(Model):
    __table_name__ = "requests"

    id = columns.UUID(primary_key=True)
    resource_type = columns.Text(required=True)      # medication | equipment
    resource_id = columns.UUID(required=True)
    resource_name = columns.Text()
    governorate = columns.Text()
    donor_id = columns.UUID(required=True)
    beneficiary_id = columns.UUID(required=True)
    status = columns.Text(required=True)
    message = columns.Text()
    requires_prescription = columns.Boolean()
    prescription_attested = columns.Boolean()
    decided_by = columns.UUID()
    decided_at = columns.DateTime()
    decision_reason = columns.Text()
    completed_by = columns.UUID()
    completed_at = columns.DateTime()
    cancelled_at = columns.DateTime()
    cancel_reason = columns.Text()
    # Affichage dans la conversation (prénom + initiale uniquement) et vignette de l'article
    donor_name = columns.Text()
    beneficiary_name = columns.Text()
    resource_photo = columns.Text()
    created_at = columns.DateTime(required=True)
    updated_at = columns.DateTime(required=True)


class RequestByBeneficiary(Model):
    __table_name__ = "requests_by_beneficiary"
    beneficiary_id = columns.UUID(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)


class RequestByDonor(Model):
    __table_name__ = "requests_by_donor"
    donor_id = columns.UUID(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)


class RequestByResource(Model):
    __table_name__ = "requests_by_resource"
    resource_id = columns.UUID(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)


class RequestByQueue(Model):
    __table_name__ = "requests_by_queue"
    queue = columns.Text(partition_key=True)
    created_at = columns.DateTime(primary_key=True, clustering_order="DESC")
    id = columns.UUID(primary_key=True)


# ---------------------------------------------------------------- messagerie
# Une conversation = une demande (conversation_id = id de la demande) : un seul fil
# par couple (bénéficiaire, article), accessible uniquement au donateur et au bénéficiaire.

class Message(Model):
    """Messages d'une conversation, dans l'ordre chronologique (timeuuid)."""
    __table_name__ = "messages_by_conversation"
    conversation_id = columns.UUID(partition_key=True)
    message_id = columns.TimeUUID(primary_key=True, clustering_order="ASC")
    sender_id = columns.UUID(required=True)
    body = columns.Text(required=True)
    created_at = columns.DateTime(required=True)


class ConversationLast(Model):
    """Dernier message d'une conversation (aperçu dans la liste)."""
    __table_name__ = "conversation_last"
    conversation_id = columns.UUID(primary_key=True)
    last_message_at = columns.DateTime()
    last_sender_id = columns.UUID()
    preview = columns.Text()


class ConversationRead(Model):
    """Accusés de lecture : date de dernière lecture de chaque participant."""
    __table_name__ = "conversation_reads"
    conversation_id = columns.UUID(partition_key=True)
    user_id = columns.UUID(primary_key=True)
    last_read_at = columns.DateTime()


class ConversationUnread(Model):
    """Compteur de messages non lus par utilisateur et par conversation (table counter)."""
    __table_name__ = "conversation_unread"
    user_id = columns.UUID(partition_key=True)
    conversation_id = columns.UUID(primary_key=True)
    unread = columns.Counter()


ALL_MODELS = [DonationRequest, RequestByBeneficiary, RequestByDonor, RequestByResource, RequestByQueue,
              Message, ConversationLast, ConversationRead, ConversationUnread]

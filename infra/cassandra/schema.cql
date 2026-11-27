-- =====================================================================
-- MedShare — schéma Cassandra complet (6 keyspaces, 26 tables)
-- Créé automatiquement par « manage.py init_cassandra » (cqlengine) ;
-- ce fichier en est la version lisible, exécutable avec : cqlsh -f schema.cql
-- Développement : SimpleStrategy RF=1. Production : NetworkTopologyStrategy RF=3.
-- =====================================================================

-- ---------------------------------------------------------------------
-- auth-service : comptes, rôles, sessions
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_auth
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q1 : lire un compte par son identifiant (profil, rafraîchissement du jeton)
CREATE TABLE IF NOT EXISTS medshare_auth.users (
    id               uuid PRIMARY KEY,
    email            text,
    password_hash    text,          -- PBKDF2-SHA256 (Django)
    first_name       text,
    last_name        text,
    phone            text,
    governorate      text,
    roles            set<text>,     -- {DONOR, BENEFICIARY} | {PHARMACIST} | {ADMIN}
    status           text,          -- ACTIVE | PENDING_VERIFICATION | SUSPENDED
    status_reason    text,
    license_number   text,          -- n° d'inscription à l'Ordre (pharmaciens)
    consent_at       timestamp,     -- loi organique 2004-63
    last_login_at    timestamp,
    token_version    int,           -- +1 à chaque changement de mot de passe (invalide les sessions)
    password_changed_at timestamp,
    created_at       timestamp,
    updated_at       timestamp
);

-- Q2 : connexion par e-mail + unicité de l'e-mail (INSERT ... IF NOT EXISTS)
CREATE TABLE IF NOT EXISTS medshare_auth.users_by_email (
    email    text PRIMARY KEY,
    user_id  uuid
);

-- Q3 : lister les comptes d'un rôle (ex. pharmaciens en attente de vérification)
CREATE TABLE IF NOT EXISTS medshare_auth.users_by_role (
    role            text,
    user_id         uuid,
    email           text,
    first_name      text,
    last_name       text,
    governorate     text,
    license_number  text,
    status          text,
    created_at      timestamp,
    PRIMARY KEY ((role), user_id)
);

-- Q4 : un jeton de rafraîchissement est-il révoqué ? (lignes écrites avec TTL = durée de vie restante)
CREATE TABLE IF NOT EXISTS medshare_auth.revoked_tokens (
    jti         text PRIMARY KEY,
    user_id     uuid,
    revoked_at  timestamp
);

-- ---------------------------------------------------------------------
-- medication-service : circuit « médicaments »
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_medications
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q5 : fiche complète d'un médicament ; transitions de statut par LWT (UPDATE ... IF status = ?)
CREATE TABLE IF NOT EXISTS medshare_medications.medications (
    id                     uuid PRIMARY KEY,
    donor_id               uuid,
    name                   text,
    dci                    text,
    dosage                 text,
    form                   text,
    quantity               int,
    lot_number             text,
    expiry_date            date,
    packaging_intact       boolean,
    requires_cold_chain    boolean,
    governorate            text,
    description            text,
    photo                  text,       -- photo principale
    photos                 list<text>, -- toutes les photos (6 max), la principale en premier
    status                 text,       -- cycle de vie technique : SOUMIS | VALIDE | REFUSE | RESERVE | REMIS | EXPIRE | RETIRE
    verification_status    text,       -- décision du pharmacien : PENDING | APPROVED | REJECTED
    availability           text,       -- UNAVAILABLE | AVAILABLE | RESERVED | DONATED | WITHDRAWN | EXPIRED
    donor_name             text,       -- affiché dans la file de vérification
    reviewed_by            uuid,       -- pharmacien ayant décidé
    reviewed_at            timestamp,
    review_checks          map<text, boolean>,   -- 4 attestations du pharmacien
    review_note            text,
    requires_prescription  boolean,
    rejection_code         text,
    rejection_reason       text,
    withdrawn_at           timestamp,
    created_at             timestamp,
    updated_at             timestamp
);

-- Q6 : file du pharmacien (status = 'SOUMIS') et catalogue (status = 'VALIDE'), du plus récent au plus ancien
CREATE TABLE IF NOT EXISTS medshare_medications.medications_by_status (
    status                 text,
    created_at             timestamp,
    id                     uuid,
    donor_id               uuid,
    name                   text,
    dci                    text,
    dosage                 text,
    form                   text,
    quantity               int,
    expiry_date            date,
    governorate            text,
    photo                  text,
    photos                 list<text>,
    requires_prescription  boolean,
    verification_status    text,
    availability           text,
    donor_name             text,
    PRIMARY KEY ((status), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Q7 : « mes dépôts » d'un donateur
CREATE TABLE IF NOT EXISTS medshare_medications.medications_by_donor (
    donor_id               uuid,
    created_at             timestamp,
    id                     uuid,
    status                 text,
    name                   text,
    dci                    text,
    dosage                 text,
    form                   text,
    quantity               int,
    expiry_date            date,
    governorate            text,
    photo                  text,
    photos                 list<text>,
    requires_prescription  boolean,
    verification_status    text,
    availability           text,
    donor_name             text,
    rejection_reason       text,
    PRIMARY KEY ((donor_id), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- ---------------------------------------------------------------------
-- equipment-service : circuit « équipements »
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_equipment
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q8 : fiche d'un équipement
CREATE TABLE IF NOT EXISTS medshare_equipment.equipment (
    id              uuid PRIMARY KEY,
    donor_id        uuid,
    title           text,
    category        text,
    condition       text,
    description     text,
    governorate     text,
    photo           text,
    photos          list<text>,
    status          text,       -- DISPONIBLE | RESERVE | REMIS | RETIRE (pas de vérification pharmaceutique)
    availability    text,       -- AVAILABLE | RESERVED | DONATED | WITHDRAWN
    removed_by      uuid,       -- administrateur (modération)
    removed_reason  text,
    created_at      timestamp,
    updated_at      timestamp
);

-- Q9 : catalogue des équipements disponibles
CREATE TABLE IF NOT EXISTS medshare_equipment.equipment_by_status (
    status       text,
    created_at   timestamp,
    id           uuid,
    donor_id     uuid,
    title        text,
    category     text,
    condition    text,
    governorate  text,
    photo        text,
    photos       list<text>,
    availability text,
    PRIMARY KEY ((status), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Q10 : « mes équipements » d'un donateur
CREATE TABLE IF NOT EXISTS medshare_equipment.equipment_by_donor (
    donor_id        uuid,
    created_at      timestamp,
    id              uuid,
    status          text,
    title           text,
    category        text,
    condition       text,
    governorate     text,
    photo           text,
    photos          list<text>,
    availability    text,
    removed_reason  text,
    PRIMARY KEY ((donor_id), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- ---------------------------------------------------------------------
-- request-service : demandes et décisions
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_requests
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q11 : fiche d'une demande ; transitions par LWT
CREATE TABLE IF NOT EXISTS medshare_requests.requests (
    id                     uuid PRIMARY KEY,
    resource_type          text,      -- medication | equipment
    resource_id            uuid,
    resource_name          text,
    governorate            text,
    donor_id               uuid,
    beneficiary_id         uuid,
    status                 text,      -- EN_ATTENTE | APPROUVEE | REFUSEE | ANNULEE | REMISE_CONFIRMEE
    message                text,
    requires_prescription  boolean,
    prescription_attested  boolean,
    decided_by             uuid,      -- donateur (le pharmacien n'intervient plus après la vérification)
    decided_at             timestamp,
    decision_reason        text,
    completed_by           uuid,
    completed_at           timestamp,
    cancelled_at           timestamp,
    cancel_reason          text,
    donor_name             text,      -- « Prénom N. » (affichage dans la conversation)
    beneficiary_name       text,
    resource_photo         text,      -- vignette de l'article
    created_at             timestamp,
    updated_at             timestamp
);

-- Q12 : « mes demandes » d'un bénéficiaire
CREATE TABLE IF NOT EXISTS medshare_requests.requests_by_beneficiary (
    beneficiary_id  uuid,
    created_at      timestamp,
    id              uuid,
    PRIMARY KEY ((beneficiary_id), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Q13 : demandes reçues par un donateur
CREATE TABLE IF NOT EXISTS medshare_requests.requests_by_donor (
    donor_id    uuid,
    created_at  timestamp,
    id          uuid,
    PRIMARY KEY ((donor_id), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Q14 : demandes d'une ressource (doublons, refus automatique des concurrentes)
CREATE TABLE IF NOT EXISTS medshare_requests.requests_by_resource (
    resource_id  uuid,
    created_at   timestamp,
    id           uuid,
    PRIMARY KEY ((resource_id), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Q15 : files de travail par (type, statut), ex. queue = 'medication:EN_ATTENTE' pour le pharmacien
CREATE TABLE IF NOT EXISTS medshare_requests.requests_by_queue (
    queue       text,
    created_at  timestamp,
    id          uuid,
    PRIMARY KEY ((queue), created_at, id)
) WITH CLUSTERING ORDER BY (created_at DESC, id ASC);

-- Messagerie : une conversation = une demande (conversation_id = requests.id)

-- Q20 : messages d'une conversation, chronologiques (polling « après tel message » : message_id > ?)
CREATE TABLE IF NOT EXISTS medshare_requests.messages_by_conversation (
    conversation_id  uuid,
    message_id       timeuuid,
    sender_id        uuid,
    body             text,
    created_at       timestamp,
    PRIMARY KEY ((conversation_id), message_id)
) WITH CLUSTERING ORDER BY (message_id ASC);

-- Q21 : aperçu du dernier message (liste des conversations, lecture IN sur les ids)
CREATE TABLE IF NOT EXISTS medshare_requests.conversation_last (
    conversation_id  uuid PRIMARY KEY,
    last_message_at  timestamp,
    last_sender_id   uuid,
    preview          text
);

-- Q22 : accusés de lecture (date de dernière lecture de chaque participant)
CREATE TABLE IF NOT EXISTS medshare_requests.conversation_reads (
    conversation_id  uuid,
    user_id          uuid,
    last_read_at     timestamp,
    PRIMARY KEY ((conversation_id), user_id)
);

-- Q23 : messages non lus d'un utilisateur, par conversation (compteur atomique)
CREATE TABLE IF NOT EXISTS medshare_requests.conversation_unread (
    user_id          uuid,
    conversation_id  uuid,
    unread           counter,
    PRIMARY KEY ((user_id), conversation_id)
);

-- ---------------------------------------------------------------------
-- notification-service : notifications (alimentées par RabbitMQ)
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_notifications
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q24 : notifications d'un utilisateur, la plus récente d'abord ; Q25 : marquer comme lue
CREATE TABLE IF NOT EXISTS medshare_notifications.notifications_by_user (
    user_id          uuid,
    notification_id  timeuuid,
    type             text,       -- ex. medication.validated, message.sent
    title            text,
    body             text,       -- jamais le contenu d'un message privé
    link             text,
    is_read          boolean,
    event_id         text,
    created_at       timestamp,
    PRIMARY KEY ((user_id), notification_id)
) WITH CLUSTERING ORDER BY (notification_id DESC);

-- Q26 : badge « non lues » de la cloche (compteur)
CREATE TABLE IF NOT EXISTS medshare_notifications.notification_unread (
    user_id  uuid PRIMARY KEY,
    unread   counter
);

-- Q27 : idempotence du consommateur (INSERT ... IF NOT EXISTS)
CREATE TABLE IF NOT EXISTS medshare_notifications.processed_events (
    event_id      text PRIMARY KEY,
    processed_at  timestamp
);

-- ---------------------------------------------------------------------
-- audit-service : historique immuable (alimenté par RabbitMQ)
-- ---------------------------------------------------------------------
CREATE KEYSPACE IF NOT EXISTS medshare_audit
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q16 : déduplication d'un événement (INSERT ... IF NOT EXISTS)
CREATE TABLE IF NOT EXISTS medshare_audit.events (
    event_id       text PRIMARY KEY,
    occurred_at    timestamp,
    type           text,
    actor_id       text,
    actor_roles    list<text>,
    resource_type  text,
    resource_id    text,
    data           text            -- JSON, sans donnée de santé
);

-- Q17 : journal d'une journée (heure de Tunis), du plus récent au plus ancien
CREATE TABLE IF NOT EXISTS medshare_audit.events_by_day (
    day            text,           -- 'AAAA-MM-JJ'
    occurred_at    timestamp,
    event_id       text,
    type           text,
    actor_id       text,
    actor_roles    list<text>,
    resource_type  text,
    resource_id    text,
    data           text,
    PRIMARY KEY ((day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

-- Q18 : historique d'une ressource (médicament, équipement, demande, compte)
CREATE TABLE IF NOT EXISTS medshare_audit.events_by_resource (
    key            text,           -- resource_id
    occurred_at    timestamp,
    event_id       text,
    type           text,
    actor_id       text,
    actor_roles    list<text>,
    resource_type  text,
    resource_id    text,
    data           text,
    PRIMARY KEY ((key), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

-- Q19 : actions réalisées par un utilisateur (« mon activité »)
CREATE TABLE IF NOT EXISTS medshare_audit.events_by_actor (
    key            text,           -- actor_id
    occurred_at    timestamp,
    event_id       text,
    type           text,
    actor_id       text,
    actor_roles    list<text>,
    resource_type  text,
    resource_id    text,
    data           text,
    PRIMARY KEY ((key), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

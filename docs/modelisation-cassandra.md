# MedShare — Modélisation Apache Cassandra

> Schéma physique exécutable : [`infra/cassandra/schema.cql`](../infra/cassandra/schema.cql)
> (6 keyspaces, 26 tables — vérifié sur Cassandra 4.1).
> Évolutions v2 : photos multiples, messagerie donateur ↔ bénéficiaire, notifications, invalidation des sessions.
> Code source des modèles : `services/*/*/models.py` (cqlengine).

## 1. Démarche

Cassandra ne fait **ni jointure, ni requête libre** : une table ne sert efficacement que les requêtes
filtrant sur sa **clé de partition**. On modélise donc **à partir des requêtes** de l'application
(méthodologie Chebotko) :

1. **Modèle conceptuel** — entités et relations du métier.
2. **Workflow applicatif** — liste exhaustive des requêtes (Q1 … Q19).
3. **Modèle logique** — une table par requête : clé de partition (K), colonnes de clustering (C↑/C↓), colonnes statiques ou dénormalisées.
4. **Modèle physique** — types CQL, ordre de tri, réplication, TTL.

Deux principes d'architecture s'ajoutent :

- **Une base par microservice** : chaque service possède son keyspace et ne lit jamais celui d'un autre
  (les échanges passent par REST interne ou RabbitMQ).
- **Dénormalisation assumée** : une même donnée est écrite dans plusieurs tables (fiche + index),
  pour que chaque lecture ne touche qu'**une seule partition**.

## 2. Modèle conceptuel

```mermaid
erDiagram
    USER ||--o{ MEDICATION : "dépose (donateur)"
    USER ||--o{ EQUIPMENT : "publie (donateur)"
    USER ||--o{ REQUEST : "demande (bénéficiaire)"
    USER ||--o{ MEDICATION : "valide / refuse (pharmacien)"
    USER ||--o{ REQUEST : "décide (pharmacien ou donateur)"
    MEDICATION ||--o{ REQUEST : "fait l'objet de"
    EQUIPMENT ||--o{ REQUEST : "fait l'objet de"
    USER ||--o{ EVENT : "réalise"
    MEDICATION ||--o{ EVENT : "trace"
    EQUIPMENT ||--o{ EVENT : "trace"
    REQUEST ||--o{ EVENT : "trace"

    USER {
        uuid id PK
        text email UK
        set roles "DONOR BENEFICIARY | PHARMACIST | ADMIN"
        text status "ACTIVE PENDING_VERIFICATION SUSPENDED"
        text license_number "pharmacien"
        text governorate
    }
    MEDICATION {
        uuid id PK
        text name_dci_dosage_form
        text lot_number
        date expiry_date
        text status "SOUMIS VALIDE REFUSE RESERVE REMIS EXPIRE RETIRE"
        map review_checks "attestations du pharmacien"
    }
    EQUIPMENT {
        uuid id PK
        text title_category_condition
        text status "DISPONIBLE RESERVE REMIS RETIRE"
    }
    REQUEST {
        uuid id PK
        text resource_type "medication | equipment"
        uuid resource_id FK
        text status "EN_ATTENTE APPROUVEE REFUSEE ANNULEE REMISE_CONFIRMEE"
        boolean prescription_attested
    }
    EVENT {
        text event_id PK
        text type "ex. medication.validated"
        timestamp occurred_at
        text data "JSON sans donnée de santé"
    }
```

### Entités ajoutées en v2

```mermaid
erDiagram
    REQUEST ||--|| CONVERSATION : "ouvre (même identifiant)"
    CONVERSATION ||--o{ MESSAGE : contient
    USER ||--o{ MESSAGE : "écrit (donateur ou bénéficiaire)"
    USER ||--o{ READ_STATE : "a lu jusqu'à"
    CONVERSATION ||--o{ READ_STATE : ""
    USER ||--o{ NOTIFICATION : reçoit
    EVENT ||--o{ NOTIFICATION : "déclenche"
    MEDICATION ||--|{ PHOTO : "1 à 6"
    EQUIPMENT ||--|{ PHOTO : "1 à 6"

    MESSAGE {
        timeuuid message_id PK
        uuid sender_id
        text body "2000 caractères max"
    }
    NOTIFICATION {
        timeuuid notification_id PK
        text type
        text title_body_link
        boolean is_read
    }
```

Choix structurants :
- **Conversation = demande** : la conversation n'est pas une entité séparée, elle réutilise l'identifiant de la
  demande. Un bénéficiaire ne peut avoir qu'une demande active par article → une seule conversation, sans table
  d'unicité supplémentaire ; les droits d'accès sont ceux de la demande (donateur et bénéficiaire uniquement).
- **Photos** : liste ordonnée `list<text>` dans la fiche (la première est la principale), recopiée dans les tables
  du catalogue pour afficher la galerie sans lecture supplémentaire. Pas de table `article_images` : une photo
  n'est jamais lue indépendamment de son article.
- **Notifications** : keyspace dédié, alimenté par RabbitMQ (aucun service n'écrit directement dedans).

**Répartition par service** : USER → `medshare_auth` · MEDICATION → `medshare_medications` ·
EQUIPMENT → `medshare_equipment` · REQUEST, CONVERSATION, MESSAGE → `medshare_requests` ·
EVENT → `medshare_audit` · NOTIFICATION → `medshare_notifications`.
Les liens entre entités de services différents sont de simples identifiants (`donor_id`, `resource_id`…),
sans contrainte d'intégrité côté base : c'est le service propriétaire qui la garantit.

## 3. Workflow applicatif : les requêtes

| # | Écran / traitement | Requête | Table |
|---|---|---|---|
| Q1 | Profil, rafraîchissement du jeton | compte par **id** | `users` |
| Q2 | Connexion, inscription | compte par **e-mail** (+ unicité) | `users_by_email` |
| Q3 | Admin : pharmaciens à vérifier | comptes par **rôle** (filtre statut) | `users_by_role` |
| Q4 | Rafraîchissement / déconnexion | jeton **révoqué ?** | `revoked_tokens` |
| Q5 | Fiche médicament, décision | médicament par **id** | `medications` |
| Q6 | File du pharmacien, catalogue | médicaments par **statut**, récents d'abord | `medications_by_status` |
| Q7 | Mes dépôts | médicaments par **donateur** | `medications_by_donor` |
| Q8 | Fiche équipement | équipement par **id** | `equipment` |
| Q9 | Catalogue équipements | équipements par **statut** | `equipment_by_status` |
| Q10 | Mes équipements | équipements par **donateur** | `equipment_by_donor` |
| Q11 | Fiche demande, décision | demande par **id** | `requests` |
| Q12 | Mes demandes | demandes par **bénéficiaire** | `requests_by_beneficiary` |
| Q13 | Demandes reçues | demandes par **donateur** | `requests_by_donor` |
| Q14 | Doublon, refus automatique | demandes par **ressource** | `requests_by_resource` |
| Q15 | File du pharmacien, suivi admin | demandes par **(type, statut)** | `requests_by_queue` |
| Q16 | Consommateur RabbitMQ | événement déjà reçu ? | `events` |
| Q17 | Historique du jour | événements par **jour** | `events_by_day` |
| Q18 | Historique d'un objet | événements par **ressource** | `events_by_resource` |
| Q19 | Mon activité | événements par **acteur** | `events_by_actor` |
| Q20 | Fil de discussion (+ polling `message_id > ?`) | messages par **conversation** | `messages_by_conversation` |
| Q21 | Liste des conversations | dernier message de **N conversations** (`IN`) | `conversation_last` |
| Q22 | Accusés de lecture ✓✓ | dernière lecture par **conversation, participant** | `conversation_reads` |
| Q23 | Badges « non lus » | compteurs par **utilisateur** | `conversation_unread` |
| Q24 | Cloche / centre de notifications | notifications par **utilisateur**, récentes d'abord | `notifications_by_user` |
| Q25 | Marquer une notification comme lue | notification par **(utilisateur, id)** | `notifications_by_user` |
| Q26 | Badge de la cloche | compteur par **utilisateur** | `notification_unread` |
| Q27 | Consommateur RabbitMQ | événement déjà transformé ? | `processed_events` |

## 4. Modèle logique (notation Chebotko)

`K` = clé de partition · `C↓` / `C↑` = clustering décroissant / croissant · les autres colonnes sont des attributs.

### medshare_auth

| Table | K | Clustering | Attributs principaux |
|---|---|---|---|
| `users` | id | — | email, password_hash, roles `set<text>`, status, license_number, consent_at… |
| `users_by_email` | email | — | user_id |
| `users_by_role` | role | user_id C↑ | email, nom, gouvernorat, license_number, status, created_at |
| `revoked_tokens` | jti | — | user_id, revoked_at — **TTL** = durée de vie restante du jeton |

### medshare_medications

| Table | K | Clustering | Attributs principaux |
|---|---|---|---|
| `medications` | id | — | fiche complète + décision du pharmacien (`reviewed_by`, `review_checks map<text,boolean>`) |
| `medications_by_status` | status | created_at C↓, id C↑ | résumé : nom, DCI, dosage, forme, péremption, gouvernorat, photo |
| `medications_by_donor` | donor_id | created_at C↓, id C↑ | résumé + status + rejection_reason |

### medshare_equipment

| Table | K | Clustering | Attributs principaux |
|---|---|---|---|
| `equipment` | id | — | fiche complète + modération (`removed_by`, `removed_reason`) |
| `equipment_by_status` | status | created_at C↓, id C↑ | résumé : titre, catégorie, état, gouvernorat, photo |
| `equipment_by_donor` | donor_id | created_at C↓, id C↑ | résumé + status + removed_reason |

### medshare_requests

| Table | K | Clustering | Attributs principaux |
|---|---|---|---|
| `requests` | id | — | ressource, parties, statut, décision, remise, annulation |
| `requests_by_beneficiary` | beneficiary_id | created_at C↓, id C↑ | — (index pur) |
| `requests_by_donor` | donor_id | created_at C↓, id C↑ | — |
| `requests_by_resource` | resource_id | created_at C↓, id C↑ | — |
| `requests_by_queue` | queue (`type:statut`) | created_at C↓, id C↑ | — |

Les tables d'index de `medshare_requests` ne contiennent **que des clés** : la liste est relue dans
`requests` avec `WHERE id IN (…)` (≤ 300 ids). Choix volontaire : une demande change souvent de
statut, et ne recopier que des clés évite de mettre à jour 4 tables à chaque transition.

#### Messagerie (v2)

| Table | K | Clustering | Attributs |
|---|---|---|---|
| `messages_by_conversation` | conversation_id | message_id (timeuuid) C↑ | sender_id, body, created_at |
| `conversation_last` | conversation_id | — | last_message_at, last_sender_id, preview (140 car.) |
| `conversation_reads` | conversation_id | user_id C↑ | last_read_at |
| `conversation_unread` | user_id | conversation_id C↑ | unread **counter** |

Un `timeuuid` comme clé de tri garantit l'unicité et l'ordre chronologique même si deux messages arrivent la même
milliseconde, et permet le rafraîchissement incrémental (`WHERE message_id > dernier_id_reçu`).

### medshare_notifications (v2)

| Table | K | Clustering | Attributs |
|---|---|---|---|
| `notifications_by_user` | user_id | notification_id (timeuuid) C↓ | type, title, body, link, is_read, event_id |
| `notification_unread` | user_id | — | unread **counter** |
| `processed_events` | event_id | — | processed_at |

### Colonnes ajoutées (v2, v3)

| Table | Colonnes | Rôle |
|---|---|---|
| `medications` (+ `medications_by_status`, `medications_by_donor`) | `verification_status`, `availability`, `donor_name` (v3) | Séparer la décision du pharmacien (`PENDING/APPROVED/REJECTED`) de la disponibilité (`AVAILABLE/RESERVED/DONATED…`) ; nom du donateur pour la file compacte |
| `equipment` (+ tables catalogue / donateur) | `availability` (v3) | Disponibilité explicite (pas de vérification pharmaceutique) |
| `users` | `token_version int`, `password_changed_at` | Invalider les sessions après un changement de mot de passe |
| `medications`, `equipment` (+ tables catalogue / donateur) | `photos list<text>` | 1 à 6 photos ; `photo` reste la principale (compatibilité) |
| `requests` | `donor_name`, `beneficiary_name`, `resource_photo` | En-tête de conversation sans appel à d'autres services |

### medshare_audit

| Table | K | Clustering | Attributs |
|---|---|---|---|
| `events` | event_id | — | type, acteur, ressource, data (JSON) |
| `events_by_day` | day | occurred_at C↓, event_id C↑ | copie complète de l'événement |
| `events_by_resource` | key (= resource_id) | occurred_at C↓, event_id C↑ | idem |
| `events_by_actor` | key (= actor_id) | occurred_at C↓, event_id C↑ | idem |

Les événements sont **immuables** : la dénormalisation complète ne coûte rien en mise à jour.

## 5. Modèle physique : exemples de requêtes CQL

```sql
-- Q2 Inscription : réservation atomique de l'e-mail (transaction légère Paxos)
INSERT INTO medshare_auth.users_by_email (email, user_id) VALUES ('a@b.tn', ?) IF NOT EXISTS;

-- Q6 File du pharmacien (les plus anciens d'abord : inversion côté application)
SELECT * FROM medshare_medications.medications_by_status WHERE status = 'SOUMIS' LIMIT 1000;

-- Q5 Validation : la transition ne réussit que si personne n'a décidé entre-temps
UPDATE medshare_medications.medications
   SET status = 'VALIDE', reviewed_by = ?, reviewed_at = ?, review_checks = ?, requires_prescription = ?
 WHERE id = ? IF status = 'SOUMIS';

-- Q4 Déconnexion : révocation qui disparaît d'elle-même à l'expiration du jeton
INSERT INTO medshare_auth.revoked_tokens (jti, user_id, revoked_at) VALUES (?, ?, ?) USING TTL 604800;

-- Q15 Demandes de médicaments en attente
SELECT id FROM medshare_requests.requests_by_queue WHERE queue = 'medication:EN_ATTENTE';
SELECT * FROM medshare_requests.requests WHERE id IN (?, ?, ?);

-- Q17 Historique du jour
SELECT * FROM medshare_audit.events_by_day WHERE day = '2026-11-16';
```

Aucune requête n'utilise `ALLOW FILTERING` ni d'index secondaire : chaque lecture cible une partition.

## 6. Cohérence entre tables dénormalisées

| Mécanisme | Où | Garantie |
|---|---|---|
| **LWT `IF NOT EXISTS`** | `users_by_email`, `events` | Unicité de l'e-mail ; un événement rejoué n'est stocké qu'une fois (idempotence du consommateur) |
| **LWT `IF status = …`** | `medications`, `equipment`, `requests` | Deux pharmaciens (ou un pharmacien et un retrait) ne peuvent pas modifier le même objet en même temps |
| **Une seule demande approuvée** | approbation = `reserve` sur la ressource (LWT `VALIDE→RESERVE`) **avant** de passer la demande à `APPROUVEE` ; en cas d'échec, `release` (compensation) | Une ressource ne peut pas être attribuée deux fois |
| **Écritures multiples** | fiche puis index (`*_by_status`, `*_by_donor`) | La fiche (source de vérité) est écrite en premier ; les index sont recalculables |
| **Suppression + insertion** | changement de statut dans `*_by_status` | Le statut est la clé de partition : la ligne change de partition |
| **Timestamps à la milliseconde** | `created_at` utilisé comme clé de clustering | La valeur relue est identique à celle écrite, la ligne d'index peut être supprimée |
| **TTL** | `revoked_tokens` | Pas de purge à programmer |
| **Compensation à l'inscription** | si l'écriture de `users` échoue, la ligne `users_by_email` est supprimée | Pas d'e-mail bloqué par un compte fantôme |
| **Version de jeton** | `users.token_version` comparé au champ `tv` du jeton de rafraîchissement | Après un changement de mot de passe, les autres sessions ne peuvent plus se renouveler |
| **Tables `counter`** | `conversation_unread`, `notification_unread` (`SET unread = unread + 1`) | Incréments atomiques sans lecture préalable ; remise à zéro par décrément de la valeur lue |
| **Idempotence des notifications** | `processed_events` (LWT) avant création | Un événement rejoué par RabbitMQ ne crée pas de doublon |
| **Photos « tout ou rien »** | si une photo est invalide, celles déjà enregistrées sont supprimées | Pas de fichiers orphelins |
| **Pas d'édition après validation** | ajout/retrait de photos refusé si le médicament n'est plus `SOUMIS` | Une modification ne peut pas contourner l'examen du pharmacien |
| **Deux axes dérivés d'une seule transition** (v3) | `status` (cycle de vie, clé de partition des files) reste la seule valeur protégée par LWT ; `verification_status` et `availability` sont recalculés et écrits **dans la même requête** | Les trois valeurs ne peuvent pas diverger ; les articles antérieurs sont recalculés à la lecture |

## 7. Taille des partitions et évolutions

| Partition | Croissance | En développement | Pour la production |
|---|---|---|---|
| `users_by_role` (`role`) | nb d'utilisateurs du rôle | 4 partitions suffisent | Bucket par mois d'inscription si > 100 000 comptes |
| `medications_by_status`, `equipment_by_status` (`status`) | nb d'objets du statut | Lecture limitée à 1 000 lignes | Clé `(status, governorate)` et/ou bucket mensuel ; statuts terminaux (`REMIS`, `REFUSE`…) avec TTL |
| `requests_by_queue` | nb de demandes par file | Lecture limitée à 300 | Bucket mensuel pour les statuts terminaux |
| `events_by_day` (`day`) | nb d'événements par jour | Partition naturellement bornée à une journée | Ajouter l'heure si > 100 000 événements / jour |
| `*_by_donor`, `*_by_beneficiary`, `events_by_actor` | activité d'une personne | Faible | Sans changement |

Recommandations de déploiement :

- `NetworkTopologyStrategy` avec **RF = 3** et lectures / écritures en **LOCAL_QUORUM** ;
- `SERIAL` / `LOCAL_SERIAL` pour les transactions légères (déjà le défaut du driver) ;
- `TimeWindowCompactionStrategy` pour les tables `events_by_*` (données chronologiques, jamais modifiées) ;
- sauvegardes par `nodetool snapshot`, et rétention de l'historique à définir avec l'INPDP.

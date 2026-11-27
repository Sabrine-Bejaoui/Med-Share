# MedShare — Architecture technique

> Plateforme de partage et de don de ressources médicales.
> Deux circuits : **médicaments** (validation obligatoire par un pharmacien) et **équipements médicaux**.

## 1. Vue d'ensemble

```mermaid
flowchart LR
    U[Navigateur<br/>React SPA :5173] --> GW[API Gateway<br/>Nginx :8000]

    GW -->|/api/auth| AUTH[auth-service<br/>Django/DRF :8001]
    GW -->|/api/medications| MED[medication-service<br/>Django/DRF :8002]
    GW -->|/api/equipment| EQ[equipment-service<br/>Django/DRF :8003]
    GW -->|/api/requests| REQ[request-service<br/>Django/DRF :8004]
    GW -->|/api/history| AUD[audit-service<br/>Django/DRF :8005]

    AUTH --> C[(Cassandra<br/>1 keyspace / service)]
    MED --> C
    EQ --> C
    REQ --> C
    AUD --> C

    MED -- événements --> MQ{{RabbitMQ<br/>exchange medshare.events}}
    EQ -- événements --> MQ
    REQ -- événements --> MQ
    AUTH -- événements --> MQ
    MQ -- tous les événements --> AUD
    MQ -- request.approved / cancelled --> MED
    MQ -- request.approved / cancelled --> EQ
```

### Principes retenus

| Principe | Choix | Pourquoi |
|---|---|---|
| Découpage | 5 microservices Django + DRF | Un service = un domaine métier = un keyspace Cassandra |
| Données | *Database per service* : un keyspace par service | Aucun service ne lit les tables d'un autre |
| Accès Cassandra | `cassandra-driver` + modèles `cqlengine` | L'ORM Django ne supporte pas Cassandra ; `django-cassandra-engine` n'est plus maintenu |
| Authentification | JWT émis par `auth-service`, vérifié localement par chaque service | Pas d'appel réseau à chaque requête |
| Synchrone | REST via la gateway | Actions de l'utilisateur |
| Asynchrone | RabbitMQ (exchange *topic* `medshare.events`) | Historique, mise à jour des disponibilités, notifications |
| Code partagé | Paquet `shared/medshare_common` | Auth JWT, permissions par rôle, connexion Cassandra, publication d'événements |
| Infra locale | Docker Compose | Cassandra ne tourne pas nativement sous Windows |

## 2. Les microservices

| Service | Port | Keyspace | Responsabilités |
|---|---|---|---|
| `auth-service` | 8001 | `medshare_auth` | Inscription, connexion, JWT, rôles, profil, vérification des pharmaciens par l'admin |
| `medication-service` | 8002 | `medshare_medications` | Offres de médicaments, file de vérification du pharmacien, validation/refus motivé, disponibilité |
| `equipment-service` | 8003 | `medshare_equipment` | Offres d'équipements (fauteuils, lits, béquilles, déambulateurs…), état, disponibilité |
| `request-service` | 8004 | `medshare_requests` | Demandes des bénéficiaires, conversations, décision du **donateur** (médicaments et équipements), confirmation de remise |
| `audit-service` | 8005 | `medshare_audit` | Historique immuable de toutes les opérations (consommateur RabbitMQ) |

La **gateway Nginx** expose un point d'entrée unique (`http://localhost:8000/api/...`) et évite les problèmes CORS.
En développement, le serveur Vite peut aussi jouer ce rôle de proxy.

## 3. Acteurs et autorisations

| Rôle | Peut faire |
|---|---|
| **Donateur** | Proposer un médicament ou un équipement, suivre ses offres, retirer une offre non réservée, **accepter ou refuser les demandes portant sur ses équipements**, confirmer la remise |
| **Bénéficiaire** | Consulter les offres **validées et disponibles**, faire une demande, suivre ses demandes, confirmer la réception |
| **Pharmacien** | Vérifier et approuver/refuser les médicaments **avant publication** ; consulter l'historique de la vérification. Son rôle s'arrête à l'approbation : les demandes, la messagerie et la remise appartiennent au donateur et au bénéficiaire (décision du 16/11, v3) |
| **Administrateur** | Gérer les comptes, **activer les comptes pharmaciens** (après contrôle du justificatif), consulter tout l'historique, statistiques |

Un pharmacien qui s'inscrit est créé avec le statut `PENDING_VERIFICATION` : il ne peut rien valider tant qu'un administrateur ne l'a pas activé.

**Cumul des rôles** : un compte « particulier » peut être à la fois `DONOR` et `BENEFICIARY`.
`PHARMACIST` et `ADMIN` sont exclusifs (un pharmacien ne valide jamais ses propres dons).
Un administrateur ne s'inscrit pas par l'API : il est créé par la commande `create_admin`.

**Jetons** : `access` (30 min) porte les rôles et le statut ; `refresh` (7 jours) est à usage unique
(rotation) et révocable (déconnexion). Un changement de statut (activation, suspension) prend effet
au prochain rafraîchissement, soit en 30 minutes au plus.

## 4. Cycles de vie (règles métier)

### Offre de médicament

```mermaid
stateDiagram-v2
    [*] --> SOUMIS: le donateur propose
    SOUMIS --> VALIDE: le pharmacien valide
    SOUMIS --> REFUSE: le pharmacien refuse (motif obligatoire)
    VALIDE --> RESERVE: demande approuvée
    RESERVE --> VALIDE: demande annulée
    RESERVE --> REMIS: remise confirmée
    VALIDE --> EXPIRE: date de péremption atteinte
    SOUMIS --> RETIRE: le donateur retire
    VALIDE --> RETIRE: le donateur retire
    REFUSE --> [*]
    REMIS --> [*]
```

- Un médicament n'est **visible des bénéficiaires que s'il est `VALIDE`**.
- Seul un utilisateur au rôle `PHARMACIST` **actif** peut faire passer `SOUMIS → VALIDE/REFUSE`.
- Une suggestion automatique (contrôle de date, détection de liste interdite, IA éventuelle) n'est **qu'une aide** : elle ne change jamais un statut.

**Contrôles au dépôt (bloquants)** : photo (ré-encodée, métadonnées GPS supprimées), péremption ≥ aujourd'hui + 90 jours,
emballage scellé, pas de chaîne du froid, attestation du donateur.

**Validation** : le pharmacien atteste 4 points (AMM en Tunisie, emballage intact, lot et péremption conformes,
hors listes exclues) et indique si une ordonnance sera exigée. Qui, quand, quelles attestations : tout est conservé.

**Alertes d'aide** (jamais bloquantes) : péremption proche, substance possiblement classée (liste indicative
à faire valider par un pharmacien référent), forme injectable, quantité importante.

**Tables** : `medications` (fiche), `medications_by_status` (file du pharmacien, catalogue),
`medications_by_donor` (mes dépôts). Chaque changement de statut passe par une transaction légère
(`IF status = ...`) : deux pharmacien·nes ne peuvent pas décider en même temps du même dépôt.

### Offre d'équipement

`DISPONIBLE → RESERVE → REMIS` (+ `RETIRE`).

- **Visible immédiatement** après publication : pas de validation pharmaceutique ni de modération préalable.
- L'administrateur peut retirer *a posteriori* une annonce non conforme (motif obligatoire, tracé dans l'historique).

### Demande d'un bénéficiaire

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE: le bénéficiaire demande
    EN_ATTENTE --> APPROUVEE: décision (pharmacien ou donateur)
    EN_ATTENTE --> REFUSEE: décision (pharmacien ou donateur), motif
    EN_ATTENTE --> ANNULEE: le bénéficiaire annule
    APPROUVEE --> REMISE_CONFIRMEE: donateur et bénéficiaire confirment
    APPROUVEE --> ANNULEE: annulation
```

- **Qui décide** : demande de **médicament** → un pharmacien actif uniquement ; demande d'**équipement** → uniquement le donateur propriétaire de l'équipement. Le service vérifie ce droit côté serveur, jamais seulement dans l'interface.
- Une ressource ne peut avoir **qu'une seule demande `APPROUVEE`** à la fois (gestion de la disponibilité).
- La remise est organisée **par le donateur et le bénéficiaire eux-mêmes** : la plateforme ne fait que mettre en relation et tracer.

## 5. Événements RabbitMQ

Exchange : `medshare.events` (type *topic*, durable). Format JSON commun :

```json
{
  "event_id": "uuid",
  "type": "medication.validated",
  "occurred_at": "2026-11-16T10:00:00Z",
  "actor": { "id": "uuid", "role": "PHARMACIST" },
  "resource": { "type": "medication", "id": "uuid" },
  "data": { "previous_status": "SOUMIS", "new_status": "VALIDE" }
}
```

| Routing key | Émis par | Consommé par |
|---|---|---|
| `user.registered`, `user.pharmacist_activated` | auth | audit |
| `medication.submitted`, `.validated`, `.rejected`, `.withdrawn`, `.handed_over` | medication | audit |
| `equipment.published`, `.withdrawn`, `.handed_over` | equipment | audit |
| `request.created`, `.approved`, `.rejected`, `.cancelled`, `.completed` | request | audit |
| `medication.reserved`, `.released` ; `equipment.reserved`, `.released`, `.removed` | medication, equipment | audit |

**Choix d'implémentation** : la réservation d'une ressource lors de l'approbation d'une demande se fait par
un appel REST **synchrone** (`POST /api/{medications|equipment}/internal/<id>/reserve/`, clé `INTERNAL_API_KEY`) :
l'approbation échoue immédiatement si la ressource n'est plus disponible, ce qui garantit une seule demande
approuvée par ressource. RabbitMQ sert à l'historique (découplé : si audit-service est arrêté, les événements
attendent dans la file durable `audit-service.events`).

## 6. Exigences légales et garde-fous — Tunisie

> ⚠️ Ce qui suit est une base de conception, **pas un avis juridique**. À faire valider par le
> Conseil National de l'Ordre des Pharmaciens de Tunisie (CNOPT), la Direction de la Pharmacie
> et du Médicament (DPM) et, pour les données, l'INPDP.

### Textes de référence à vérifier

| Domaine | Texte | Conséquence pour MedShare |
|---|---|---|
| Monopole pharmaceutique | Loi n° 73-55 du 3 août 1973 (professions pharmaceutiques) | La délivrance de médicaments relève du pharmacien : il valide chaque médicament et décide de chaque demande ; la plateforme ne « dispense » rien |
| Autorisation de mise sur le marché | Loi n° 85-91 du 22 novembre 1985 | Seuls les médicaments disposant d'une AMM en Tunisie sont acceptés |
| Substances vénéneuses / stupéfiants | Réglementation des tableaux A, B, C ; loi n° 92-52 (stupéfiants) | Stupéfiants et psychotropes exclus ; médicaments listés soumis à ordonnance |
| Données personnelles et de santé | Loi organique n° 2004-63 du 27 juillet 2004, INPDP | Déclaration / autorisation préalable auprès de l'INPDP, consentement explicite, minimisation |

À notre connaissance, aucun texte tunisien n'organise explicitement le don de médicaments entre
particuliers : c'est précisément pourquoi la validation pharmaceutique humaine est le pivot du système.

### Garde-fous implémentés

L'application doit être conçue pour **respecter** le cadre, pas pour le contourner :

1. **Validation pharmaceutique obligatoire** avant toute visibilité ; décision humaine tracée (qui, quand, motif).
2. **Gratuité** : aucun prix, aucun paiement, aucune contrepartie.
3. **Catégories exclues d'office** (configurables) : stupéfiants et psychotropes, médicaments nécessitant la chaîne du froid, produits entamés ou déconditionnés, préparations magistrales, médicaments à usage hospitalier.
4. **Informations obligatoires** : nom commercial et DCI, dosage, forme, n° de lot, date de péremption, quantité, état de l'emballage, photo. Refus automatique *proposé* si la péremption est trop proche (seuil configurable).
5. **Médicaments sur ordonnance** : le pharmacien peut exiger une ordonnance du bénéficiaire avant d'approuver la demande.
6. **Traçabilité** : historique immuable dans `audit-service` (rappel de lot possible).
7. **Données de santé** = données sensibles (loi organique 2004-63) : minimisation, consentement explicite à l'inscription, accès restreint au pharmacien concerné, ordonnances jamais visibles du donateur.
9. **Pharmaciens** : inscription avec numéro d'inscription à l'Ordre ; activation manuelle par l'administrateur après contrôle.
8. **Avertissement** affiché aux utilisateurs : la plateforme ne remplace ni un avis médical ni une dispensation en officine.

## 6 bis. Déploiement conteneurisé

```
Navigateur ──► gateway (Nginx :8080) ──► auth / medication / equipment / request / audit (Gunicorn :8000)
                    │                              │                 │
                    └─ React compilé               ▼                 ▼
                                               Cassandra         RabbitMQ ──► audit-consumer
```

`docker compose --profile app up -d --build`. Chaque service attend que les keyspaces soient créés
(`cassandra-init`) et que RabbitMQ soit prêt ; la passerelle attend que les 5 services soient « healthy ».
En production, il resterait à ajouter HTTPS (certificat sur la passerelle), un stockage objet pour les photos,
un cluster Cassandra à 3 nœuds (`NetworkTopologyStrategy`, RF=3) et la planification de `expire_medications`.

## 7. Arborescence du projet

```
MedShare/
├── docker-compose.yml          # Infra : Cassandra, RabbitMQ (+ services plus tard)
├── .env.example                # Variables d'environnement (copier en .env)
├── README.md
├── docs/
│   └── architecture.md         # Ce document
├── infra/
│   ├── cassandra/init/         # Scripts CQL exécutés au démarrage
│   └── nginx/                  # Configuration de la gateway (étape ultérieure)
├── scripts/
│   └── check-infra.ps1         # Vérification de l'infrastructure
├── shared/
│   └── medshare_common/        # Paquet Python commun (JWT, rôles, Cassandra, RabbitMQ)
├── services/
│   ├── auth-service/
│   │   ├── manage.py
│   │   ├── requirements.txt
│   │   ├── Dockerfile
│   │   ├── config/             # settings.py, urls.py, wsgi.py
│   │   └── accounts/           # models.py (cqlengine), serializers.py, views.py, urls.py, tests/
│   ├── medication-service/     # même structure, app « medications »
│   ├── equipment-service/      # app « equipment »
│   ├── request-service/        # app « donation_requests »
│   └── audit-service/          # app « history » + commande consume_events
└── frontend/                   # React (Vite)
    └── src/
        ├── api/                # client HTTP (axios) + intercepteur JWT
        ├── auth/               # contexte d'authentification, routes protégées
        ├── components/
        ├── pages/              # par rôle : donor/, beneficiary/, pharmacist/, admin/
        └── assets/             # logo MedShare
```

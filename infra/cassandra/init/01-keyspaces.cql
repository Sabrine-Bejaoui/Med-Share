-- MedShare : un keyspace par microservice (pattern "database per service").
-- SimpleStrategy / RF=1 : suffisant pour un seul nœud en développement.
-- En production : NetworkTopologyStrategy avec RF=3.

CREATE KEYSPACE IF NOT EXISTS medshare_auth
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE KEYSPACE IF NOT EXISTS medshare_medications
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE KEYSPACE IF NOT EXISTS medshare_equipment
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE KEYSPACE IF NOT EXISTS medshare_requests
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE KEYSPACE IF NOT EXISTS medshare_audit
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE KEYSPACE IF NOT EXISTS medshare_notifications
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

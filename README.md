# MedShare

Plateforme de don et de redistribution de médicaments et de matériel médical. Les donateurs publient
des articles, un pharmacien valide chaque médicament, et les bénéficiaires en font la demande puis
échangent avec le donateur jusqu'à la remise.

## Technologies

- Frontend : React 18 (Vite)
- Backend : 6 microservices Python, Django + Django REST Framework
- Base de données : Apache Cassandra 4.1
- Messagerie : RabbitMQ
- Passerelle : Nginx
- Conteneurs : Docker Compose

## Prérequis

- Docker Desktop
- Un fichier `.env` à la racine : copier `.env.example` en `.env` et compléter les valeurs
  (`JWT_SECRET`, `INTERNAL_API_KEY`, `MEDSHARE_ADMIN_PASSWORD`, `MEDSHARE_DEMO_PASSWORD`).

## Lancer l'application

```powershell
docker compose --profile app up -d --build
```

Ouvrir http://localhost:8080. Arrêt (les données sont conservées) :

```powershell
docker compose --profile app down
```

Données de démonstration (facultatif, une fois l'application lancée) :

```powershell
.\scripts\seed-demo.ps1 -Auth http://localhost:8080/api/auth -Med http://localhost:8080/api/medications -Eq http://localhost:8080/api/equipment
```

## Mode développement

Prérequis supplémentaires : Python 3.12 et Node.js 20+.

```powershell
.\scripts\init-all.ps1    # une fois : infrastructure Docker, environnement Python, dépendances, tables
.\scripts\start-all.ps1   # lance les services et le frontend sur http://localhost:5173
.\scripts\stop-all.ps1    # arrête les services
```

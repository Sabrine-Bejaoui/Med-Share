class Status:
    DISPONIBLE = "DISPONIBLE"   # visible dès la publication (pas de modération préalable)
    RESERVE = "RESERVE"         # le donateur a accepté une demande
    REMIS = "REMIS"             # remise confirmée
    RETIRE = "RETIRE"           # retiré par le donateur ou par l'administrateur (motif)

    ALL = (DISPONIBLE, RESERVE, REMIS, RETIRE)


# Pas de vérification pharmaceutique pour les équipements (publication immédiate).
VERIFICATION_NOT_REQUIRED = "NOT_REQUIRED"

AVAILABILITY_BY_STATUS = {
    Status.DISPONIBLE: "AVAILABLE",
    Status.RESERVE: "RESERVED",
    Status.REMIS: "DONATED",
    Status.RETIRE: "WITHDRAWN",
}


def availability_for(status: str) -> str:
    return AVAILABILITY_BY_STATUS.get(status, "UNAVAILABLE")


CATEGORIES = {
    "FAUTEUIL_ROULANT": "Fauteuil roulant",
    "LIT_MEDICAL": "Lit médical",
    "MATELAS_ANTI_ESCARRES": "Matelas anti-escarres",
    "BEQUILLES": "Béquilles",
    "CANNE": "Canne",
    "DEAMBULATEUR": "Déambulateur",
    "CHAISE_PERCEE": "Chaise percée / garde-robe",
    "LEVE_PERSONNE": "Lève-personne",
    "ATTELLE_ORTHESE": "Attelle / orthèse",
    "TENSIOMETRE": "Tensiomètre",
    "AEROSOL": "Appareil d'aérosolthérapie",
    "AUTRE": "Autre",
}

CONDITIONS = {
    "NEUF": "Neuf",
    "TRES_BON": "Très bon état",
    "BON": "Bon état",
    "USAGE": "Usagé mais fonctionnel",
}

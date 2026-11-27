"""Statuts, formes galéniques et motifs de refus du circuit « médicaments »."""


class Status:
    SOUMIS = "SOUMIS"        # déposé par le donateur, en attente du pharmacien
    VALIDE = "VALIDE"        # validé par un pharmacien : visible des bénéficiaires
    REFUSE = "REFUSE"        # refusé par un pharmacien (motif obligatoire)
    RESERVE = "RESERVE"      # une demande a été approuvée (étape request-service)
    REMIS = "REMIS"          # remise confirmée
    EXPIRE = "EXPIRE"        # date de péremption atteinte
    RETIRE = "RETIRE"        # retiré par le donateur (ou l'administrateur)

    ALL = (SOUMIS, VALIDE, REFUSE, RESERVE, REMIS, EXPIRE, RETIRE)


class Verification:
    """Décision du pharmacien sur l'article (indépendante de sa disponibilité)."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class Availability:
    """Disponibilité de l'article pour les bénéficiaires (indépendante de la vérification)."""
    UNAVAILABLE = "UNAVAILABLE"   # pas encore approuvé, ou refusé
    AVAILABLE = "AVAILABLE"       # approuvé et demandable : visible au catalogue
    RESERVED = "RESERVED"         # le donateur a accepté une demande
    DONATED = "DONATED"           # remise confirmée : plus demandable
    WITHDRAWN = "WITHDRAWN"       # retiré par le donateur
    EXPIRED = "EXPIRED"


# Le champ technique `status` (cycle de vie, clé de partition des files) détermine les deux axes.
AVAILABILITY_BY_STATUS = {
    Status.SOUMIS: Availability.UNAVAILABLE,
    Status.REFUSE: Availability.UNAVAILABLE,
    Status.VALIDE: Availability.AVAILABLE,
    Status.RESERVE: Availability.RESERVED,
    Status.REMIS: Availability.DONATED,
    Status.RETIRE: Availability.WITHDRAWN,
    Status.EXPIRE: Availability.EXPIRED,
}


def verification_for(status: str, current: str | None = None) -> str:
    if status == Status.SOUMIS:
        return Verification.PENDING
    if status == Status.REFUSE:
        return Verification.REJECTED
    if status in (Status.VALIDE, Status.RESERVE, Status.REMIS):
        return Verification.APPROVED
    return current or Verification.PENDING  # RETIRE / EXPIRE : la décision passée est conservée


def availability_for(status: str) -> str:
    return AVAILABILITY_BY_STATUS.get(status, Availability.UNAVAILABLE)


FORMS = {
    "COMPRIME": "Comprimé",
    "GELULE": "Gélule",
    "SACHET": "Sachet / poudre",
    "SIROP": "Sirop",
    "SUSPENSION": "Suspension buvable",
    "GOUTTES": "Gouttes",
    "POMMADE": "Pommade",
    "CREME": "Crème / gel",
    "COLLYRE": "Collyre",
    "SPRAY": "Spray / aérosol",
    "SUPPOSITOIRE": "Suppositoire",
    "INJECTABLE": "Injectable",
    "AUTRE": "Autre",
}

REJECTION_REASONS = {
    "PEREMPTION": "Date de péremption trop proche ou dépassée",
    "EMBALLAGE": "Emballage entamé, abîmé ou non scellé",
    "CHAINE_DU_FROID": "Médicament nécessitant la chaîne du froid",
    "STUPEFIANT_PSYCHOTROPE": "Stupéfiant ou psychotrope : redistribution interdite",
    "USAGE_HOSPITALIER": "Médicament réservé à l'usage hospitalier",
    "SANS_AMM": "Pas d'autorisation de mise sur le marché en Tunisie",
    "INFORMATIONS": "Informations insuffisantes ou incohérentes",
    "PHOTO": "Photo absente, illisible ou non conforme",
    "AUTRE": "Autre motif (précisé en commentaire)",
}

# Points que le pharmacien atteste en validant (traçabilité réglementaire).
VALIDATION_CHECKLIST = {
    "amm_tunisie": "Le médicament dispose d'une AMM en Tunisie",
    "emballage_intact": "L'emballage est scellé et en bon état (d'après la photo et la déclaration)",
    "peremption_conforme": "La date de péremption et le numéro de lot sont lisibles et conformes",
    "hors_listes_exclues": "Ce n'est ni un stupéfiant, ni un psychotrope, ni un produit hospitalier ou de chaîne du froid",
}

"""Rôles et statuts de compte communs à tous les services."""

DONOR = "DONOR"
BENEFICIARY = "BENEFICIARY"
PHARMACIST = "PHARMACIST"
ADMIN = "ADMIN"

ALL_ROLES = frozenset({DONOR, BENEFICIARY, PHARMACIST, ADMIN})

# Un « particulier » peut cumuler donateur et bénéficiaire.
MEMBER_ROLES = frozenset({DONOR, BENEFICIARY})

# Rôles exclusifs : ils ne se combinent avec aucun autre
# (un pharmacien ne doit jamais valider ses propres dons).
EXCLUSIVE_ROLES = frozenset({PHARMACIST, ADMIN})

# Rôles qu'un visiteur peut choisir à l'inscription (ADMIN : commande dédiée uniquement).
SELF_REGISTRABLE_ROLES = frozenset({DONOR, BENEFICIARY, PHARMACIST})


class AccountStatus:
    ACTIVE = "ACTIVE"
    # Pharmacien inscrit mais pas encore vérifié par un administrateur.
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    SUSPENDED = "SUSPENDED"

    ALL = frozenset({ACTIVE, PENDING_VERIFICATION, SUSPENDED})


def validate_role_combination(roles: set[str]) -> str | None:
    """Retourne un message d'erreur si la combinaison de rôles est interdite, sinon None."""
    if not roles:
        return "Au moins un rôle est obligatoire."
    unknown = roles - ALL_ROLES
    if unknown:
        return f"Rôle(s) inconnu(s) : {', '.join(sorted(unknown))}."
    exclusive = roles & EXCLUSIVE_ROLES
    if exclusive and len(roles) > 1:
        return f"Le rôle {next(iter(exclusive))} ne peut pas être combiné avec un autre rôle."
    return None

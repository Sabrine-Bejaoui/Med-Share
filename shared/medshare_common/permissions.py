"""Permissions DRF par rôle.

Toutes exigent un compte ACTIF : un pharmacien en attente de vérification
ou un compte suspendu n'a aucun droit métier.
"""
from rest_framework.permissions import BasePermission

from .roles import ADMIN, BENEFICIARY, DONOR, PHARMACIST


def _is_authenticated(request) -> bool:
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated)


class IsActiveUser(BasePermission):
    message = "Votre compte n'est pas actif."

    def has_permission(self, request, view):
        return _is_authenticated(request) and request.user.is_active


def HasRole(*roles: str):
    """Fabrique une permission « compte actif ET au moins un de ces rôles »."""

    class _HasRole(BasePermission):
        message = f"Action réservée au(x) rôle(s) : {', '.join(roles)}."

        def has_permission(self, request, view):
            return (
                _is_authenticated(request)
                and request.user.is_active
                and request.user.has_role(*roles)
            )

    _HasRole.__name__ = f"HasRole_{'_'.join(roles)}"
    return _HasRole


IsDonor = HasRole(DONOR)
IsBeneficiary = HasRole(BENEFICIARY)
IsPharmacist = HasRole(PHARMACIST)
IsAdmin = HasRole(ADMIN)

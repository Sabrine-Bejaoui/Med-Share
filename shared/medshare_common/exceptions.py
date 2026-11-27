from rest_framework.exceptions import APIException


class Conflict(APIException):
    """409 : l'action est incompatible avec l'état actuel de la ressource."""

    status_code = 409
    default_detail = "Conflit avec l'état actuel de la ressource."
    default_code = "conflict"

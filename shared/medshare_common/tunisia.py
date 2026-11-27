"""Référentiels propres à la Tunisie."""

GOVERNORATES = (
    "Ariana", "Béja", "Ben Arous", "Bizerte", "Gabès", "Gafsa",
    "Jendouba", "Kairouan", "Kasserine", "Kébili", "Le Kef", "Mahdia",
    "La Manouba", "Médenine", "Monastir", "Nabeul", "Sfax", "Sidi Bouzid",
    "Siliana", "Sousse", "Tataouine", "Tozeur", "Tunis", "Zaghouan",
)

# Numéro tunisien : 8 chiffres, préfixe +216 facultatif.
PHONE_REGEX = r"^(\+216)?[2-9]\d{7}$"

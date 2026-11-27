import getpass
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts import services
from accounts.models import UserByEmail
from medshare_common.roles import ADMIN, AccountStatus


class Command(BaseCommand):
    help = (
        "Crée un compte administrateur (impossible via l'API d'inscription). "
        "E-mail : --email ou MEDSHARE_ADMIN_EMAIL ; mot de passe : MEDSHARE_ADMIN_PASSWORD ou saisie."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email")
        parser.add_argument("--first-name", default="Admin")
        parser.add_argument("--last-name", default="MedShare")

    def handle(self, *args, **options):
        email = (options["email"] or os.environ.get("MEDSHARE_ADMIN_EMAIL") or "").strip().lower()
        if not email:
            raise CommandError("Indiquez --email ou la variable MEDSHARE_ADMIN_EMAIL.")
        if UserByEmail.objects(email=email).first():
            self.stdout.write(self.style.WARNING(f"Un compte existe déjà pour {email} : rien à faire."))
            return

        password = os.environ.get("MEDSHARE_ADMIN_PASSWORD") or getpass.getpass("Mot de passe : ")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages))

        user = services.create_user(
            email=email, password=password,
            first_name=options["first_name"], last_name=options["last_name"],
            roles={ADMIN}, status=AccountStatus.ACTIVE,
        )
        self.stdout.write(self.style.SUCCESS(f"Administrateur créé : {user.email} ({user.id})"))

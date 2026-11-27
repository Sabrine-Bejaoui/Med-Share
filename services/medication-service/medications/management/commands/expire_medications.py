from django.core.management.base import BaseCommand

from medications import services


class Command(BaseCommand):
    help = "Passe au statut EXPIRE les médicaments périmés (à planifier une fois par jour)."

    def handle(self, *args, **options):
        count = services.expire_overdue()
        self.stdout.write(self.style.SUCCESS(f"{count} médicament(s) passé(s) au statut EXPIRE."))

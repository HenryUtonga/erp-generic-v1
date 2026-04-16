from django.core.management.base import BaseCommand
from core.management.commands.send_email_queue import handle_loop


class Command(BaseCommand):
    help = "Continuously sends pending emails from EmailQueue"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Email queue worker started"))
        handle_loop()

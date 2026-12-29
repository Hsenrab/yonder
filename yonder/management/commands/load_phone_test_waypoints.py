from django.core.management.base import BaseCommand, CommandError

from shared.access.models import Person
from yonder.sample_data import load_phone_test_waypoints


class Command(BaseCommand):
    help = "Load fictional Waypoints for the phone test."

    def add_arguments(self, parser):
        parser.add_argument("owner_email")

    def handle(self, *args, **options):
        person = Person.objects.filter(
            email=options["owner_email"], active=True, level=Person.Level.OWNER
        ).first()
        if person is None:
            raise CommandError("Choose an active Owner by email.")
        load_phone_test_waypoints(person)
        self.stdout.write("Phone-test Waypoints loaded.")

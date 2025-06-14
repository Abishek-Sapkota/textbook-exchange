from django.conf import settings
from django.core.management import CommandError, call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from catalog.models import Book, College
from listings.models import Listing

# Fictional students for the demo. Anyone can log in as them, so they hold nothing private.
DEMO_PASSWORD = "demo-kitab-2026"
STUDENTS = [("asha", "Asha (demo)"), ("bikash", "Bikash (demo)"), ("chandra", "Chandra (demo)")]
OFFERS = [
    ("good", 450, "Clean copy. A few pencil notes in the first two chapters."),
    ("fair", 280, "Cover is worn but every page is there."),
    ("new", 700, "Bought by mistake, never used."),
    ("worn", 150, "Old and well used. Fine for exam practice."),
]


class Command(BaseCommand):
    help = "Create demo students and listings. Safe to run more than once."

    def add_arguments(self, parser):
        parser.add_argument("--public-demo", action="store_true", help="Allow it with DEBUG off.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["public_demo"]:
            raise CommandError("This creates accounts with a known password. Pass --public-demo.")
        call_command("seed_catalog", stdout=self.stdout)
        colleges = list(College.objects.all()[: len(STUDENTS)])
        students = []
        for (name, display_name), college in zip(STUDENTS, colleges, strict=True):
            email = f"{name}@demo.example"
            user = User.objects.filter(email=email).first() or User.objects.create_user(
                email, DEMO_PASSWORD, display_name=display_name, college=college
            )
            students.append(user)
        for n, book in enumerate(Book.objects.order_by("pk")):
            condition, price, description = OFFERS[n % len(OFFERS)]
            Listing.objects.get_or_create(
                seller=students[n % len(students)],
                book=book,
                defaults={
                    "condition": condition,
                    "price_npr": price + 20 * n,
                    "description": description,
                },
            )
        self.stdout.write(f"Demo ready. Log in as asha@demo.example / {DEMO_PASSWORD}")

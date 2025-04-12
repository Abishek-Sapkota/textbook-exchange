from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Book, College, Course

COLLEGES = [
    ("Pulchowk Campus", "Lalitpur"),
    ("Thapathali Campus", "Kathmandu"),
    ("Paschimanchal Campus", "Pokhara"),
    ("Purwanchal Campus", "Dharan"),
    ("Kathmandu University", "Dhulikhel"),
    ("St. Xavier's College", "Kathmandu"),
    ("Nepal Commerce Campus", "Kathmandu"),
]

# (program, semester, course name, textbook title)
COURSES = [
    ("BE Computer", 1, "Engineering Mathematics I", "Engineering Mathematics"),
    ("BE Computer", 1, "Engineering Physics", "Engineering Physics"),
    ("BE Computer", 3, "Data Structures and Algorithms", "Data Structures and Algorithms"),
    ("BE Civil", 1, "Engineering Mathematics I", "Engineering Mathematics"),
    ("BE Civil", 2, "Engineering Drawing", "Engineering Drawing"),
    ("BCA", 1, "Computer Fundamentals", "Computer Fundamentals and Applications"),
    ("BCA", 2, "C Programming", "Programming in C"),
    ("BCA", 4, "Database Management System", "Database System Concepts"),
    ("BBA", 1, "Principles of Management", "Principles of Management"),
    ("BBA", 2, "Financial Accounting", "Financial Accounting"),
    ("BBA", 3, "Business Statistics", "Business Statistics"),
]


class Command(BaseCommand):
    help = "Add sample colleges, courses and textbooks. Safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        for name, city in COLLEGES:
            College.objects.get_or_create(name=name, defaults={"city": city})
        for program, semester, course_name, title in COURSES:
            course, _ = Course.objects.get_or_create(
                program=program, semester=semester, name=course_name
            )
            # Not get_or_create: users may have added several books with this title.
            book = Book.objects.filter(title=title, authors="Various authors").first()
            if book is None:
                book = Book.objects.create(title=title, authors="Various authors")
            book.courses.add(course)
        self.stdout.write("Catalog seeded.")

from django.contrib.postgres.indexes import GinIndex, OpClass
from django.db import models
from django.db.models.functions import Upper


class College(models.Model):
    name = models.CharField(max_length=150, unique=True)
    city = models.CharField(max_length=60)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Course(models.Model):
    program = models.CharField(max_length=80)
    semester = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["program", "semester", "name"]
        constraints = [
            models.UniqueConstraint(fields=["program", "semester", "name"], name="course_unique"),
            models.CheckConstraint(
                condition=models.Q(semester__gte=1, semester__lte=10), name="course_semester_range"
            ),
        ]

    def __str__(self):
        return f"{self.program} sem {self.semester}: {self.name}"


class Book(models.Model):
    title = models.CharField(max_length=200)
    authors = models.CharField(max_length=200)
    edition = models.CharField(max_length=40, blank=True)
    # NULL rather than "" so that many books without an ISBN can coexist.
    isbn13 = models.CharField(max_length=13, unique=True, null=True, blank=True)  # noqa: DJ001
    courses = models.ManyToManyField(Course, blank=True, related_name="books")

    class Meta:
        ordering = ["title", "id"]
        indexes = [
            GinIndex(fields=["title"], opclasses=["gin_trgm_ops"], name="book_title_trgm"),
            # icontains compares UPPER(title), which the index above cannot serve.
            GinIndex(OpClass(Upper("title"), name="gin_trgm_ops"), name="book_title_upper_trgm"),
        ]

    def __str__(self):
        return self.title

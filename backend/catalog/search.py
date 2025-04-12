from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q

from .isbn import normalise_isbn


def search_books(queryset, text, prefix=""):
    """Match an exact ISBN, or a title that contains or resembles the text, best first.

    prefix is the path to the book, e.g. "book__" when searching listings.
    """
    isbn = normalise_isbn(text)
    if len(isbn) == 13 and isbn.isdigit():
        return queryset.filter(**{f"{prefix}isbn13": isbn})
    title = f"{prefix}title"
    return (
        queryset.filter(
            Q(**{f"{title}__icontains": text}) | Q(**{f"{title}__trigram_word_similar": text})
        )
        .annotate(score=TrigramWordSimilarity(text, title))
        .order_by("-score", *queryset.model._meta.ordering)
    )

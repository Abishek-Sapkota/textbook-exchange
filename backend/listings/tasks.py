from django.db.models import Q

from config.celery import app
from notifications.models import Notification
from notifications.services import notify

from . import services
from .models import Listing, WantedBook


@app.task(name="listings.tasks.expire_reservations", ignore_result=True)
def expire_reservations():
    services.expire_due()
    services.release_orphaned()


@app.task(name="listings.tasks.notify_wanted", ignore_result=True)
def notify_wanted(listing_id):
    listing = Listing.objects.filter(pk=listing_id, status=Listing.Status.ACTIVE).first()
    if listing is None:
        return
    wanted = (
        WantedBook.objects.filter(book_id=listing.book_id)
        .filter(Q(max_price_npr__isnull=True) | Q(max_price_npr__gte=listing.price_npr))
        .exclude(user_id=listing.seller_id)
        .select_related("user")
    )
    for entry in wanted:
        notify(entry.user, Notification.Kind.WANTED_MATCH, listing, f"wanted_match:{listing.pk}")

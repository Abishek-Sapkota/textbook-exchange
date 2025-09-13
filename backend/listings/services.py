"""Every change to a listing's or a reservation's state goes through here.

Lock order: each function locks the Listing row first and only then touches its
reservation. Because every writer queues on the same row in the same order, two
of them can never each hold a lock the other is waiting for (a deadlock).

State read before the lock may be stale, so it is always checked after it.
"""

from datetime import timedelta
from functools import partial

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from notifications.models import Notification
from notifications.services import notify

from .models import Listing, Reservation

EXPIRY_BATCH_SIZE = 50


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This is no longer available."
    default_code = "conflict"


def _lock_listing(listing_id):
    return get_object_or_404(Listing.objects.select_for_update(), pk=listing_id)


def _notify_on_commit(user, kind, reservation):
    # robust: the change is already committed, so a failed notification must not
    # turn a successful request into an error.
    transaction.on_commit(
        partial(notify, user, kind, reservation.listing, f"{kind}:{reservation.pk}"),
        robust=True,
    )


def _set_status(obj, new_status):
    obj.status = new_status
    # A Listing also has updated_at, which update_fields would otherwise skip.
    extra = ["updated_at"] if isinstance(obj, Listing) else []
    obj.save(update_fields=["status", *extra])


def _is_overdue(reservation):
    return reservation.expires_at <= timezone.now()


def _expire(reservation):
    """The caller must hold the lock on reservation.listing."""
    _set_status(reservation, Reservation.Status.EXPIRED)
    _set_status(reservation.listing, Listing.Status.ACTIVE)
    for user in (reservation.buyer, reservation.listing.seller):
        _notify_on_commit(user, Notification.Kind.EXPIRED, reservation)


def _lock_reservation(reservation_id, listing):
    reservation = Reservation.objects.select_for_update().get(pk=reservation_id)
    reservation.listing = listing
    return reservation


@transaction.atomic
def reserve(listing_id, buyer):
    listing = _lock_listing(listing_id)
    if listing.seller_id == buyer.pk:
        raise ValidationError({"detail": "You cannot reserve your own listing."})

    if listing.status == Listing.Status.RESERVED:
        held = listing.reservations.select_for_update().filter(status=Reservation.Status.HELD)
        if not held:
            _set_status(listing, Listing.Status.ACTIVE)
        for reservation in held:
            if _is_overdue(reservation):
                reservation.listing = listing
                _expire(reservation)

    if listing.status != Listing.Status.ACTIVE:
        raise Conflict("This listing is not available.")

    # A guard against hoarding, not an exact limit: simultaneous requests may slip one past.
    holds = Reservation.objects.filter(
        buyer=buyer, status=Reservation.Status.HELD, expires_at__gt=timezone.now()
    )
    if holds.count() >= settings.MAX_HOLDS_PER_BUYER:
        raise ValidationError(
            {"detail": f"You can hold {settings.MAX_HOLDS_PER_BUYER} books at a time."}
        )

    reservation = Reservation.objects.create(
        listing=listing,
        buyer=buyer,
        expires_at=timezone.now() + timedelta(hours=settings.RESERVATION_HOLD_HOURS),
    )
    _set_status(listing, Listing.Status.RESERVED)
    _notify_on_commit(listing.seller, Notification.Kind.RESERVED, reservation)
    return reservation


def _own_reservation(reservation_id, user):
    """Anyone who is neither the buyer nor the seller gets a 404.

    Read without a lock: buyer, seller and listing of a reservation never change.
    """
    mine = Q(buyer=user) | Q(listing__seller=user)
    return get_object_or_404(Reservation.objects.filter(mine), pk=reservation_id)


@transaction.atomic
def cancel(reservation_id, user):
    found = _own_reservation(reservation_id, user)
    listing = _lock_listing(found.listing_id)
    reservation = _lock_reservation(found.pk, listing)
    if reservation.status != Reservation.Status.HELD:
        raise Conflict("This reservation has already ended.")

    _set_status(reservation, Reservation.Status.CANCELLED)
    _set_status(listing, Listing.Status.ACTIVE)
    other = listing.seller if user.pk == reservation.buyer_id else reservation.buyer
    _notify_on_commit(other, Notification.Kind.CANCELLED, reservation)
    return reservation


def complete(reservation_id, user):
    # Not decorated with atomic: an overdue hold is expired inside the block, and
    # the error is raised after it so that the expiry stays committed.
    with transaction.atomic():
        found = _own_reservation(reservation_id, user)
        listing = _lock_listing(found.listing_id)
        if listing.seller_id != user.pk:
            raise PermissionDenied("Only the seller can complete a reservation.")
        reservation = _lock_reservation(found.pk, listing)
        if reservation.status != Reservation.Status.HELD:
            raise Conflict("This reservation has already ended.")

        overdue = _is_overdue(reservation)
        if overdue:
            _expire(reservation)
        else:
            _set_status(reservation, Reservation.Status.COMPLETED)
            _set_status(listing, Listing.Status.SOLD)
            _notify_on_commit(reservation.buyer, Notification.Kind.COMPLETED, reservation)

    if overdue:
        raise Conflict("This reservation has expired.")
    return reservation


def _lock_own_active_listing(listing_id, user):
    listing = _lock_listing(listing_id)
    if listing.seller_id != user.pk:
        raise PermissionDenied("Only the seller can change this listing.")
    if listing.status != Listing.Status.ACTIVE:
        raise Conflict("You can only change a listing while it is for sale.")
    return listing


def delete_photo_file(listing):
    """Delete the file once the change is committed, since a rollback can't bring it back."""
    if listing.photo:
        transaction.on_commit(
            partial(listing.photo.storage.delete, listing.photo.name), robust=True
        )


@transaction.atomic
def remove_photo(listing_id):
    """For moderators, so it works whatever the listing's status."""
    listing = _lock_listing(listing_id)
    delete_photo_file(listing)
    listing.photo = ""
    listing.save(update_fields=["photo", "updated_at"])


@transaction.atomic
def update(listing_id, user, changes):
    listing = _lock_own_active_listing(listing_id, user)
    if "photo" in changes:
        delete_photo_file(listing)
    for field, value in changes.items():
        setattr(listing, field, value)
    listing.save(update_fields=[*changes, "updated_at"])
    return listing


@transaction.atomic
def withdraw(listing_id, user):
    listing = _lock_own_active_listing(listing_id, user)
    _set_status(listing, Listing.Status.WITHDRAWN)
    return listing


@transaction.atomic
def _expire_if_due(reservation_id, listing_id):
    listing = _lock_listing(listing_id)
    reservation = _lock_reservation(reservation_id, listing)
    # Someone else may have finished with it while we waited for the lock.
    if reservation.status != Reservation.Status.HELD or not _is_overdue(reservation):
        return False
    _expire(reservation)
    return True


def expire_due(batch_size=EXPIRY_BATCH_SIZE):
    """Expire every overdue hold, one short transaction each. Returns how many."""
    expired = 0
    while True:
        due = list(
            Reservation.objects.filter(
                status=Reservation.Status.HELD, expires_at__lte=timezone.now()
            )
            .order_by("expires_at")
            .values_list("pk", "listing_id")[:batch_size]
        )
        if not due:
            return expired
        for reservation_id, listing_id in due:
            expired += _expire_if_due(reservation_id, listing_id)


def _reserved_without_hold():
    held = Reservation.objects.filter(listing=OuterRef("pk"), status=Reservation.Status.HELD)
    return Listing.objects.filter(~Exists(held), status=Listing.Status.RESERVED)


@transaction.atomic
def _release_if_orphaned(listing_id):
    listing = Listing.objects.select_for_update().filter(pk=listing_id).first()
    if listing and _reserved_without_hold().filter(pk=listing_id).exists():
        _set_status(listing, Listing.Status.ACTIVE)


def release_orphaned():
    """Free listings whose hold vanished because the buyer's account was deleted."""
    for listing_id in list(_reserved_without_hold().values_list("pk", flat=True)):
        _release_if_orphaned(listing_id)

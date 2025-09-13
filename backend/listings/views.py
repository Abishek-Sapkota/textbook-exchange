from functools import partial

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from chat.models import Conversation

from . import services
from .filters import ListingFilter
from .models import Listing, Reservation, WantedBook
from .serializers import (
    ListingSerializer,
    ListingUpdateSerializer,
    ReservationSerializer,
    WantedSerializer,
)
from .tasks import notify_wanted


def listing_queryset():
    return Listing.objects.select_related("seller__college", "book").prefetch_related(
        "book__courses"
    )


def reservation_queryset():
    return Reservation.objects.select_related(
        "buyer__college", "listing__seller__college", "listing__book"
    ).prefetch_related("listing__book__courses")


def visible_to(user):
    """Active listings, plus others the user sells, reserved or asked about."""
    visible = Q(status=Listing.Status.ACTIVE)
    if user.is_authenticated:
        reserved = Reservation.objects.filter(listing=OuterRef("pk"), buyer=user)
        chatted = Conversation.objects.filter(listing=OuterRef("pk"), buyer=user)
        visible |= Q(seller=user) | Q(Exists(reserved)) | Q(Exists(chatted))
    return listing_queryset().filter(visible)


def queue_wanted_notifications(listing_id):
    # retry=False: do not retry publishing while a user waits for the response.
    notify_wanted.apply_async(args=[listing_id], retry=False)


class PhotoThrottle(UserRateThrottle):
    """Counts only requests that may carry a photo, since cleaning one is slow."""

    scope = "photo"

    def allow_request(self, request, view):
        if not (request.content_type or "").startswith("multipart/"):
            return True
        return super().allow_request(request, view)


class ListingList(generics.ListCreateAPIView):
    throttle_classes = [PhotoThrottle]
    serializer_class = ListingSerializer
    filterset_class = ListingFilter

    def get_queryset(self):
        queryset = listing_queryset()
        if self.request.query_params.get("mine") not in ("true", "1"):
            return queryset.filter(status=Listing.Status.ACTIVE)
        if not self.request.user.is_authenticated:
            return queryset.none()
        return queryset.filter(seller=self.request.user)

    def perform_create(self, serializer):
        listing = serializer.save(seller=self.request.user)
        # robust: the listing is saved, so a broker outage is only logged.
        transaction.on_commit(partial(queue_wanted_notifications, listing.pk), robust=True)


class ListingDetail(generics.RetrieveAPIView):
    throttle_classes = [PhotoThrottle]
    serializer_class = ListingSerializer
    filter_backends = []

    def get_queryset(self):
        return visible_to(self.request.user)

    def patch(self, request, pk):
        listing = self.get_object()
        serializer = ListingUpdateSerializer(listing, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update(listing.pk, request.user, serializer.validated_data)
        return Response(self.get_serializer(self.get_object()).data)


class ListingWithdraw(generics.GenericAPIView):
    serializer_class = ListingSerializer
    filter_backends = []

    def get_queryset(self):
        return visible_to(self.request.user)

    def post(self, request, pk):
        services.withdraw(self.get_object().pk, request.user)
        return Response(self.get_serializer(self.get_object()).data)


class ReservationAction(generics.GenericAPIView):
    """Base for the POSTs that answer with a reservation. The service does the checks."""

    serializer_class = ReservationSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = []
    success_status = status.HTTP_200_OK
    transition = None

    def post(self, request, pk):
        reservation = self.transition(pk, request.user)
        reservation = reservation_queryset().get(pk=reservation.pk)
        return Response(self.get_serializer(reservation).data, status=self.success_status)


class ListingReserve(ReservationAction):
    transition = staticmethod(services.reserve)
    success_status = status.HTTP_201_CREATED


class ReservationCancel(ReservationAction):
    transition = staticmethod(services.cancel)


class ReservationComplete(ReservationAction):
    transition = staticmethod(services.complete)


class ReservationList(generics.ListAPIView):
    serializer_class = ReservationSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = []

    def get_queryset(self):
        user = self.request.user
        roles = {"buyer": Q(buyer=user), "seller": Q(listing__seller=user)}
        role = self.request.query_params.get("role")
        if not role:
            return reservation_queryset().filter(roles["buyer"] | roles["seller"])
        if role not in roles:
            raise ValidationError({"role": "Use 'buyer' or 'seller'."})
        return reservation_queryset().filter(roles[role])


class OwnWanted:
    serializer_class = WantedSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = []

    def get_queryset(self):
        return (
            WantedBook.objects.filter(user=self.request.user)
            .select_related("book")
            .prefetch_related("book__courses")
        )


class WantedList(OwnWanted, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError:
            raise ValidationError({"book_id": "This book is already on your list."}) from None


class WantedDetail(OwnWanted, generics.DestroyAPIView):
    pass

from django.db.models import OuterRef, Prefetch, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from listings.models import Listing, Reservation
from listings.views import visible_to

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer, StartConversationSerializer
from .services import conversations_for


class ConversationList(generics.ListAPIView):
    serializer_class = ConversationSerializer
    queryset = Conversation.objects.none()  # for the API schema
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        messages = Message.objects.select_related("sender__college").order_by("-id")
        last_sent_at = messages.filter(conversation=OuterRef("pk")).values("created_at")[:1]
        return (
            conversations_for(self.request.user)
            .select_related("buyer__college", "listing__seller__college", "listing__book")
            .prefetch_related(
                "listing__book__courses",
                Prefetch("messages", queryset=messages[:1], to_attr="latest_messages"),
            )
            .annotate(activity=Coalesce(Subquery(last_sent_at), "created_at"))
            .order_by("-activity", "-id")
        )

    @extend_schema(
        request=StartConversationSerializer,
        responses={200: ConversationSerializer, 201: ConversationSerializer},
    )
    def post(self, request):
        data = StartConversationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        listing = get_object_or_404(visible_to(request.user), pk=data.validated_data["listing_id"])
        if listing.seller_id == request.user.id:
            raise ValidationError({"listing_id": ["You cannot message yourself."]})

        conversation = Conversation.objects.filter(listing=listing, buyer=request.user).first()
        created = False
        if conversation is None:
            if not can_start_conversation(request.user, listing):
                raise ValidationError({"listing_id": ["This listing is no longer available."]})
            # Safe under simultaneous requests because of the one_chat_per_buyer constraint.
            conversation, created = Conversation.objects.get_or_create(
                listing=listing, buyer=request.user
            )
        conversation = self.get_queryset().get(pk=conversation.pk)
        return Response(self.get_serializer(conversation).data, status=201 if created else 200)


def can_start_conversation(user, listing):
    if listing.status == Listing.Status.ACTIVE:
        return True
    return listing.reservations.filter(
        buyer=user, status__in=[Reservation.Status.HELD, Reservation.Status.COMPLETED]
    ).exists()


class MessageList(generics.ListAPIView):
    serializer_class = MessageSerializer
    queryset = Message.objects.none()
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        conversation = get_object_or_404(conversations_for(self.request.user), pk=self.kwargs["pk"])
        return conversation.messages.select_related("sender__college").order_by("-id")

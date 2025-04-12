from django.db.models import Q

from .models import Conversation


def conversations_for(user):
    """Conversations the user takes part in, as buyer or as the listing's seller."""
    return Conversation.objects.filter(Q(buyer=user) | Q(listing__seller=user))

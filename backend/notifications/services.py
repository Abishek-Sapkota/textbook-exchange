from .models import Notification


def notify(user, kind, listing, dedupe_key):
    """Create a notification once. Repeating the same dedupe_key is a no-op."""
    return Notification.objects.get_or_create(
        user=user, dedupe_key=dedupe_key, defaults={"kind": kind, "listing": listing}
    )

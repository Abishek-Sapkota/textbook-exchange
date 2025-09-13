from django.apps import AppConfig
from django.db.models.signals import post_delete


def _delete_photo(sender, instance, **kwargs):
    from .services import delete_photo_file

    delete_photo_file(instance)


class ListingsConfig(AppConfig):
    name = "listings"

    def ready(self):
        # A signal, because deleting a seller's account takes their listings with it.
        post_delete.connect(_delete_photo, sender="listings.Listing", dispatch_uid="delete_photo")

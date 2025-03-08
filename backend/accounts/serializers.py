from rest_framework import serializers

from catalog.serializers import CollegeSerializer

from .models import User


class PublicUserSerializer(serializers.ModelSerializer):
    college = CollegeSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "display_name", "college"]

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

from catalog.models import College
from catalog.serializers import CollegeSerializer

from .models import User

EMAIL_TAKEN = "An account with this email already exists."


def check_password_strength(password, user, field):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from error


def password_field():
    # Spaces are part of a password, and the length cap limits hashing work.
    return serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class PublicUserSerializer(serializers.ModelSerializer):
    college = CollegeSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "display_name", "college"]


class MeSerializer(PublicUserSerializer):
    college_id = serializers.PrimaryKeyRelatedField(
        source="college",
        queryset=College.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )

    class Meta(PublicUserSerializer.Meta):
        fields = [*PublicUserSerializer.Meta.fields, "email", "college_id"]
        read_only_fields = ["email"]

    def update(self, user, validated_data):
        for field, value in validated_data.items():
            setattr(user, field, value)
        # Saving every column could undo a password change made at the same moment.
        user.save(update_fields=list(validated_data))
        return user


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = password_field()
    display_name = serializers.CharField(max_length=60)
    college_id = serializers.PrimaryKeyRelatedField(
        source="college", queryset=College.objects.all(), required=False, allow_null=True
    )

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(EMAIL_TAKEN)
        return value

    def validate(self, attrs):
        user = User(email=attrs["email"], display_name=attrs["display_name"])
        check_password_strength(attrs["password"], user, "password")
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError as error:
            # Another request took the email after validate_email ran.
            raise serializers.ValidationError({"email": [EMAIL_TAKEN]}) from error


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = password_field()


class PasswordChangeSerializer(serializers.Serializer):
    current_password = password_field()
    new_password = password_field()

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        check_password_strength(attrs["new_password"], self.context["request"].user, "new_password")
        return attrs

from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

from businesses.models import Membership

from .models import User

EMAIL_TAKEN = 'Ya hay una cuenta con este correo. Inicia sesión.'


EMAIL_NEEDED = 'Escribe tu correo.'
EMAIL_ERRORS = {
    'invalid': 'Escribe un correo completo, como nombre@gmail.com.',
    'blank': EMAIL_NEEDED,
    'null': EMAIL_NEEDED,
    'required': EMAIL_NEEDED,
}
PASSWORD_NEEDED = 'Escribe tu contraseña.'


def plain_email(value):
    """Lowercase, and only plain letters: lookalikes (ı, ſ) would let one address pass for
    another."""
    if not value.isascii():
        raise serializers.ValidationError('Escribe el correo sin tildes ni letras especiales.')
    return value.lower()


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=254, error_messages=EMAIL_ERRORS)
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name', 'phone')

    def validate_email(self, value):
        value = plain_email(value)
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(EMAIL_TAKEN)
        return value

    def validate(self, attrs):
        # The unsaved user lets Django reject passwords that look like the name or email.
        # username holds the part before the @, so that part alone is rejected too.
        personal_data = {key: value for key, value in attrs.items() if key != 'password'}
        user = User(username=attrs['email'].split('@')[0], **personal_data)
        try:
            validate_password(attrs['password'], user=user)
        except ValidationError as error:
            raise serializers.ValidationError({'password': error.messages}) from error
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(
                    # People log in with their email; Django still requires a unique username
                    username=uuid4().hex,
                    email=validated_data['email'],
                    password=validated_data['password'],
                    first_name=validated_data.get('first_name', ''),
                    last_name=validated_data.get('last_name', ''),
                    phone=validated_data.get('phone', ''),
                )
        except IntegrityError as error:
            # Two sign-ups with the same email at the same time
            raise serializers.ValidationError({'email': [EMAIL_TAKEN]}) from error


class ChangeEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, error_messages=EMAIL_ERRORS)
    password = serializers.CharField(
        trim_whitespace=False,
        error_messages={
            'blank': PASSWORD_NEEDED,
            'null': PASSWORD_NEEDED,
            'required': PASSWORD_NEEDED,
        },
    )

    def validate_email(self, value):
        return plain_email(value)


# --- Only to describe the API (openapi.yaml): these views build their answers by hand -------


class SessionSerializer(serializers.Serializer):
    """A session: the 15-minute token. The long one travels in an httpOnly cookie."""

    access = serializers.CharField()


class SignedUpSerializer(serializers.Serializer):
    message = serializers.CharField()
    email = serializers.EmailField()


class MeSerializer(serializers.Serializer):
    """Who is logged in and what they can do, so the panel shows the right menu."""

    email = serializers.EmailField()
    full_name = serializers.CharField()
    email_verified = serializers.BooleanField()
    role = serializers.ChoiceField(choices=Membership.ROLE_CHOICES, allow_null=True)
    business_name = serializers.CharField(allow_null=True)
    professional_id = serializers.IntegerField(allow_null=True)


class PasswordResetSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField()


class ConfirmEmailSerializer(serializers.Serializer):
    token = serializers.CharField()


class EmailChangedSerializer(serializers.Serializer):
    email = serializers.EmailField()
    message = serializers.CharField()

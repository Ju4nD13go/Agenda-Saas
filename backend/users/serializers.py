from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import User

EMAIL_TAKEN = 'Ya hay una cuenta con este correo. Inicia sesión.'


EMAIL_NEEDED = 'Escribe tu correo.'


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        max_length=254,
        error_messages={
            'invalid': 'Escribe un correo completo, como nombre@gmail.com.',
            'blank': EMAIL_NEEDED,
            'null': EMAIL_NEEDED,
            'required': EMAIL_NEEDED,
        },
    )
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name', 'phone')

    def validate_email(self, value):
        if not value.isascii():
            # Lookalike letters would let one address pass for another
            raise serializers.ValidationError('Escribe el correo sin tildes ni letras especiales.')
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(EMAIL_TAKEN)
        return value.lower()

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

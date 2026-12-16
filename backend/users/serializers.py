from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import serializers

from .models import User


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name', 'phone')

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Ya hay una cuenta con este correo. Inicia sesión.')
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
        user = User.objects.create_user(
            # People log in with their email; Django still requires a unique username
            username=uuid4().hex,
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            phone=validated_data.get('phone', ''),
        )
        return user

from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers

from .models import Business, Invitation, Membership, Professional, Service


class BusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'address',
            'phone',
            'logo_url',
            'timezone',
            'currency',
            'is_active',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('slug', 'created_at', 'updated_at')

    def create(self, validated_data):
        owner = self.context['request'].user
        validated_data['slug'] = slugify(validated_data['name'])
        validated_data['owner'] = owner
        with transaction.atomic():
            business = super().create(validated_data)
            Membership.objects.create(user=owner, business=business, role=Membership.OWNER)
        return business


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = (
            'id',
            'name',
            'description',
            'duration_minutes',
            'price',
            'category',
            'is_active',
            'created_at',
        )
        read_only_fields = ('created_at',)


class ProfessionalSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    email = serializers.EmailField(source='user.email', read_only=True)
    services = ServiceSerializer(many=True, read_only=True)
    service_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Service.objects.none(),
        write_only=True,
        source='services',
        error_messages={
            'does_not_exist': 'Ese servicio no existe o está desactivado en tu negocio.'
        },
    )

    class Meta:
        model = Professional
        fields = (
            'id',
            'full_name',
            'email',
            'bio',
            'photo_url',
            'services',
            'service_ids',
            'is_active',
            'created_at',
        )
        read_only_fields = ('created_at',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only services of the owner's own business can be assigned (rule 1)
        business = self.context.get('business')
        if business is not None:
            self.fields['service_ids'].child_relation.queryset = business.services.filter(
                is_active=True
            )

    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.email


class PublicProfessionalSerializer(serializers.ModelSerializer):
    """What clients see on the booking page: never the team's email or phone (rule 7)."""

    full_name = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()

    class Meta:
        model = Professional
        fields = ('id', 'full_name', 'bio', 'photo_url', 'services')

    def get_services(self, obj):
        # Filtered in Python so the view's prefetch is reused
        bookable = [
            service
            for service in obj.services.all()
            if service.is_active and service.business_id == obj.business_id
        ]
        return ServiceSerializer(bookable, many=True).data

    def get_full_name(self, obj):
        return obj.user.get_full_name() or 'Profesional'


BAD_EMAIL = 'Escribe un correo completo, como nombre@gmail.com.'


class InvitationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        error_messages={
            'invalid': BAD_EMAIL,
            'blank': BAD_EMAIL,
            'null': BAD_EMAIL,
            'required': BAD_EMAIL,
        }
    )
    services = ServiceSerializer(many=True, read_only=True)
    service_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Service.objects.none(),
        write_only=True,
        required=False,
        source='services',
        error_messages={
            'does_not_exist': 'Ese servicio no existe o está desactivado en tu negocio.'
        },
    )

    class Meta:
        model = Invitation
        fields = ('id', 'email', 'services', 'service_ids', 'created_at', 'expires_at')
        read_only_fields = ('created_at', 'expires_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        business = self.context.get('business')
        if business is not None:
            self.fields['service_ids'].child_relation.queryset = business.services.filter(
                is_active=True
            )

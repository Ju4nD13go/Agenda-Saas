from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils.text import slugify
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.phones import PHONE, ten_digits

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
        extra_kwargs = {'phone': {'error_messages': {'max_length': PHONE}}}

    def validate_phone(self, value):
        # Public on the booking page, for clients to write on WhatsApp: saved like theirs
        return ten_digits(value) if value.strip() else ''


class PublicBusinessSerializer(serializers.ModelSerializer):
    """The business on its public booking page: what a client needs, nothing internal (no
    sequential id that tells how many businesses exist, no dates)."""

    class Meta:
        model = Business
        fields = (
            'name',
            'slug',
            'description',
            'address',
            'phone',
            'logo_url',
            'timezone',
            'currency',
        )


SLUG_LENGTH = Business._meta.get_field('slug').max_length


def free_slug(name):
    """The business's link: its name without accents or symbols, numbered when it's taken
    («barberia-la-esquina-2»). A name with no letters at all («💈») becomes «negocio»."""
    # Room left for «-9999», so the number never gets cut
    base = slugify(name)[: SLUG_LENGTH - 5].strip('-') or 'negocio'
    taken = set(Business.objects.filter(slug__startswith=base).values_list('slug', flat=True))
    if base not in taken:
        return base
    number = 2
    while f'{base}-{number}' in taken:
        number += 1
    return f'{base}-{number}'


def create_with_free_slug(**fields):
    for _ in range(5):
        slug = free_slug(fields['name'])
        try:
            with transaction.atomic():
                return Business.objects.create(slug=slug, **fields)
        except IntegrityError:
            # Another business took that link a moment ago: try the next number
            if not Business.objects.filter(slug=slug).exists():
                raise
    raise IntegrityError('No free link for this business name')


class ServiceSerializer(serializers.ModelSerializer):
    price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0'),
        error_messages={'min_value': 'El precio no puede ser negativo.'},
    )
    duration_minutes = serializers.IntegerField(
        min_value=5,
        max_value=24 * 60,
        error_messages={
            'min_value': 'Un servicio dura al menos 5 minutos.',
            'max_value': 'Un servicio dura máximo 24 horas (1440 minutos).',
            'invalid': 'Escribe la duración en minutos, por ejemplo 30.',
        },
    )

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


class StarterServiceSerializer(ServiceSerializer):
    """A service chosen in the guided setup: only what the owner sees there."""

    class Meta(ServiceSerializer.Meta):
        fields = ('name', 'duration_minutes', 'price')


class NewBusinessSerializer(BusinessSerializer):
    """Opening a business. The guided setup also sends its first services and whether the
    owner attends clients, so it is all created at once: a phone that loses signal halfway
    never leaves half a business behind."""

    services = StarterServiceSerializer(
        many=True,
        required=False,
        write_only=True,
        max_length=20,
        error_messages={'max_length': 'Empieza con máximo 20 servicios; agrega los demás después.'},
    )
    owner_attends = serializers.BooleanField(
        required=False,
        default=False,
        write_only=True,
        help_text='The owner attends clients too: they become the first professional.',
    )

    class Meta(BusinessSerializer.Meta):
        fields = (*BusinessSerializer.Meta.fields, 'services', 'owner_attends')

    def create(self, validated_data):
        services = validated_data.pop('services', [])
        owner_attends = validated_data.pop('owner_attends')
        owner = self.context['request'].user
        with transaction.atomic():
            business = create_with_free_slug(owner=owner, **validated_data)
            Membership.objects.create(user=owner, business=business, role=Membership.OWNER)
            created = Service.objects.bulk_create(
                Service(business=business, **service) for service in services
            )
            # Professional.user is unique: someone deactivated in another business keeps that
            # row, so they can't attend here yet (known debt in CLAUDE.md)
            if owner_attends and not Professional.objects.filter(user=owner).exists():
                professional = Professional.objects.create(business=business, user=owner)
                professional.services.set(created)
        return business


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

    def get_full_name(self, obj) -> str:
        return obj.user.get_full_name() or obj.user.email


class PublicProfessionalSerializer(serializers.ModelSerializer):
    """What clients see on the booking page: never the team's email or phone (rule 7)."""

    full_name = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()

    class Meta:
        model = Professional
        fields = ('id', 'full_name', 'bio', 'photo_url', 'services')

    @extend_schema_field(ServiceSerializer(many=True))
    def get_services(self, obj):
        # Filtered in Python so the view's prefetch is reused
        bookable = [
            service
            for service in obj.services.all()
            if service.is_active and service.business_id == obj.business_id
        ]
        return ServiceSerializer(bookable, many=True).data

    def get_full_name(self, obj) -> str:
        return obj.user.get_full_name() or 'Profesional'


BAD_EMAIL = 'Escribe un correo completo, como nombre@gmail.com.'


NAME_NEEDED = 'Escribe el nombre de la persona.'


class InvitationSerializer(serializers.ModelSerializer):
    name = serializers.CharField(
        max_length=60,
        error_messages={
            'blank': NAME_NEEDED,
            'null': NAME_NEEDED,
            'required': NAME_NEEDED,
            'max_length': 'Escribe un nombre más corto (máximo 60 letras).',
        },
    )
    # Optional: without it, the owner shares the link on WhatsApp
    email = serializers.EmailField(
        required=False,
        allow_blank=True,
        error_messages={'invalid': BAD_EMAIL, 'null': BAD_EMAIL},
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
        fields = ('id', 'name', 'email', 'services', 'service_ids', 'created_at', 'expires_at')
        read_only_fields = ('created_at', 'expires_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        business = self.context.get('business')
        if business is not None:
            self.fields['service_ids'].child_relation.queryset = business.services.filter(
                is_active=True
            )


# --- Only to describe the API (openapi.yaml): these views build their answers by hand -------


class SentInvitationSerializer(InvitationSerializer):
    """An invitation just created or sent again. The link is shown this once, never stored."""

    link = serializers.CharField(read_only=True)

    class Meta(InvitationSerializer.Meta):
        fields = (*InvitationSerializer.Meta.fields, 'link')


class AddProfessionalSerializer(serializers.Serializer):
    """Only the owner ("Yo también atiendo") or someone who was on the team before."""

    email = serializers.EmailField()
    bio = serializers.CharField(required=False, allow_blank=True)
    photo_url = serializers.CharField(required=False, allow_blank=True)
    service_ids = serializers.ListField(child=serializers.IntegerField(), required=False)


class InvitationPageSerializer(serializers.Serializer):
    """What the invited person sees. invited_by is a first name, never an email (rule 7)."""

    business_name = serializers.CharField()
    invited_by = serializers.CharField()
    name = serializers.CharField(allow_blank=True)
    email = serializers.EmailField(
        allow_null=True, help_text='None: an open link, the person writes their own.'
    )
    has_account = serializers.BooleanField()


class InvitationAcceptSerializer(serializers.Serializer):
    """With a session, nothing: the account joins. Without one, the new account's details."""

    first_name = serializers.CharField(required=False, help_text='Needed without a session.')
    last_name = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, help_text='Only with an open link.')
    password = serializers.CharField(required=False, help_text='Needed without a session.')

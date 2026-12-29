from zoneinfo import available_timezones

from django.core.exceptions import ValidationError
from django.db import models

from users.models import User


def validate_time_zone(value):
    """Only IANA names zoneinfo can load (e.g. America/Bogota); anything else would 500."""
    if value not in available_timezones():
        raise ValidationError('Zona horaria no válida. Usa un nombre como America/Bogota.')


class Business(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='businesses')
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    logo_url = models.URLField(blank=True)
    timezone = models.CharField(
        max_length=50, default='America/Bogota', validators=[validate_time_zone]
    )
    currency = models.CharField(max_length=3, default='COP')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'businesses'

    def __str__(self):
        return self.name


class Service(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='services')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(duration_minutes__gte=5), name='service_lasts_at_least_5_minutes'
            ),
            # Also from the admin, which doesn't go through the API's check
            models.CheckConstraint(
                condition=models.Q(price__gte=0), name='service_price_not_negative'
            ),
        ]

    def __str__(self):
        return f'{self.business.name} - {self.name}'


class Professional(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='professionals')
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='professional_profile')
    bio = models.TextField(blank=True)
    photo_url = models.URLField(blank=True)
    services = models.ManyToManyField(Service, related_name='professionals', blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.get_full_name()} - {self.business.name}'


class Membership(models.Model):
    """Who can enter a business's panel. In the beta a person belongs to one business."""

    OWNER = 'owner'
    STAFF = 'staff'
    ROLE_CHOICES = [(OWNER, 'Dueño'), (STAFF, 'Profesional')]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='membership')
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['business'], condition=models.Q(role='owner'), name='one_owner_per_business'
            )
        ]

    def __str__(self):
        return f'{self.user} - {self.business} ({self.get_role_display()})'


class Invitation(models.Model):
    """An owner invites someone; they join the team only by opening the link.

    With an email, the link goes by email too and only that account can use it. Without one
    (shared on WhatsApp), the link is the only key: the person writes their own email when
    they accept. Only a hash of the link's token is stored: whoever reads the database
    can't use it.
    """

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='invitations')
    # Who the link is for, so the owner can tell pending invitations apart
    name = models.CharField(max_length=60, blank=True)
    email = models.EmailField(blank=True)
    token_hash = models.CharField(max_length=64, unique=True)
    services = models.ManyToManyField(Service, blank=True, related_name='+')
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['business', 'email'],
                condition=models.Q(accepted_at__isnull=True, cancelled_at__isnull=True)
                & ~models.Q(email=''),
                name='one_open_invitation_per_email',
            )
        ]

    def __str__(self):
        return f'{self.name or self.email} → {self.business}'

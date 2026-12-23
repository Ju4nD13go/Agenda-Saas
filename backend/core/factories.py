"""factory_boy factories shared by every app's tests."""

import datetime as dt

import factory
from django.utils import timezone

from appointments.models import Schedule
from businesses.models import Business, Membership, Professional, Service
from users.models import User


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f'user{n}')
    email = factory.Sequence(lambda n: f'user{n}@example.com')
    first_name = 'Ana'
    last_name = 'Pérez'
    # Most tests are about accounts in use; sign-up tests start unconfirmed on their own
    email_verified_at = factory.LazyFunction(timezone.now)


class BusinessFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Business
        skip_postgeneration_save = True  # the hooks save what they create

    owner = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f'Barbería {n}')
    slug = factory.Sequence(lambda n: f'barberia-{n}')
    timezone = 'America/Bogota'

    @factory.post_generation
    def owner_membership(business, create, extracted, **kwargs):
        if create:
            Membership.objects.get_or_create(
                user=business.owner, defaults={'business': business, 'role': Membership.OWNER}
            )


class ServiceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Service

    business = factory.SubFactory(BusinessFactory)
    name = 'Corte'
    duration_minutes = 60
    price = 25000


class ProfessionalFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Professional
        skip_postgeneration_save = True  # the hooks save what they create

    business = factory.SubFactory(BusinessFactory)
    user = factory.SubFactory(UserFactory)

    @factory.post_generation
    def staff_membership(professional, create, extracted, **kwargs):
        """Staff of the business, unless the person already belongs somewhere (e.g. the owner)."""
        if create:
            Membership.objects.get_or_create(
                user=professional.user,
                defaults={'business': professional.business, 'role': Membership.STAFF},
            )


class ScheduleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Schedule

    professional = factory.SubFactory(ProfessionalFactory)
    day_of_week = 0
    start_time = dt.time(9, 0)
    end_time = dt.time(11, 0)

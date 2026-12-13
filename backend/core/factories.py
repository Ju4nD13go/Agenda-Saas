"""factory_boy factories shared by every app's tests."""

import datetime as dt

import factory

from appointments.models import Schedule
from businesses.models import Business, Professional, Service
from users.models import User


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f'user{n}')
    email = factory.Sequence(lambda n: f'user{n}@example.com')
    first_name = 'Ana'
    last_name = 'Pérez'


class BusinessFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Business

    owner = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f'Barbería {n}')
    slug = factory.Sequence(lambda n: f'barberia-{n}')
    timezone = 'America/Bogota'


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

    business = factory.SubFactory(BusinessFactory)
    user = factory.SubFactory(UserFactory)


class ScheduleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Schedule

    professional = factory.SubFactory(ProfessionalFactory)
    day_of_week = 0
    start_time = dt.time(9, 0)
    end_time = dt.time(11, 0)

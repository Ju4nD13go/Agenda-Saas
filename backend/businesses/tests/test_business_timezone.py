import pytest
from django.core.exceptions import ValidationError

from businesses.serializers import BusinessSerializer
from core.factories import BusinessFactory

pytestmark = pytest.mark.django_db


def test_unknown_time_zone_is_rejected_by_the_model():
    business = BusinessFactory.build(timezone='Marte/Olympus')

    with pytest.raises(ValidationError) as error:
        business.full_clean(exclude=['owner'])

    assert 'timezone' in error.value.message_dict


def test_unknown_time_zone_is_rejected_by_the_api_serializer():
    serializer = BusinessSerializer(data={'name': 'Barbería Sur', 'timezone': 'Marte/Olympus'})

    assert not serializer.is_valid()
    assert 'timezone' in serializer.errors


def test_valid_iana_time_zone_is_accepted():
    serializer = BusinessSerializer(data={'name': 'Barbería Sur', 'timezone': 'America/Bogota'})

    assert serializer.is_valid(), serializer.errors

import pytest
from django.contrib import admin
from django.urls import reverse

from core.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize('model', admin.site._registry, ids=lambda model: model.__name__)
@pytest.mark.parametrize('page', ['changelist', 'add'])
def test_admin_pages_load(client, rf, model, page):
    superuser = UserFactory(is_staff=True, is_superuser=True)
    client.force_login(superuser)
    request = rf.get('/')
    request.user = superuser
    if page == 'add' and not admin.site._registry[model].has_add_permission(request):
        pytest.skip('this admin is read-only by design (e.g. revoked sessions)')
    name = f'admin:{model._meta.app_label}_{model._meta.model_name}_{page}'

    assert client.get(reverse(name)).status_code == 200


@pytest.mark.parametrize('model', admin.site._registry, ids=lambda model: model.__name__)
def test_admin_search_works(client, model):
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    name = f'admin:{model._meta.app_label}_{model._meta.model_name}_changelist'

    assert client.get(reverse(name), {'q': 'Carlos'}).status_code == 200

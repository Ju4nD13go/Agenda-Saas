"""The API description (openapi.yaml) that the frontend's TypeScript client is generated from."""

import importlib
from pathlib import Path

import pytest
import yaml
from django.conf import settings
from django.core.management import call_command
from django.test import override_settings
from django.urls import Resolver404, clear_url_caches, resolve
from drf_spectacular.drainage import GENERATOR_STATS

SCHEMA_FILE = Path(settings.BASE_DIR) / 'openapi.yaml'
REGENERATE = 'uv run python manage.py spectacular --file openapi.yaml --validate --fail-on-warn'


@pytest.fixture(scope='module')
def generated(tmp_path_factory):
    """The description as the code says it today. Fails on any view it cannot describe."""
    GENERATOR_STATS.reset()
    out = tmp_path_factory.mktemp('schema') / 'openapi.yaml'
    call_command('spectacular', '--file', str(out), '--validate', '--fail-on-warn')
    return out.read_bytes()


@pytest.fixture(scope='module')
def schema(generated):
    return yaml.safe_load(generated)


def follow(schema, node):
    """The component a $ref points to, or the node itself."""
    while '$ref' in node:
        node = schema['components']['schemas'][node['$ref'].rsplit('/', 1)[-1]]
    return node


def ok_body(schema, path, method='get'):
    responses = schema['paths'][path][method]['responses']
    ok = next(code for code in responses if code.startswith('2'))
    return follow(schema, responses[ok]['content']['application/json']['schema'])


def test_every_view_is_described(generated):
    # The fixture already failed if a view had no description; this keeps the reason visible
    assert generated


def test_the_saved_description_is_up_to_date(generated):
    saved = SCHEMA_FILE.read_bytes() if SCHEMA_FILE.exists() else b''
    assert saved == generated, f'openapi.yaml is out of date. In backend/, run: {REGENERATE}'


def test_paths_match_what_the_frontend_calls(schema):
    # The frontend's axios instance already adds /api
    assert '/users/me/' in schema['paths']
    assert not any(path.startswith('/api/') for path in schema['paths'])
    assert schema['servers'] == [{'url': '/api'}]


def test_the_booking_page_shows_the_team_by_name_only(schema):
    """Rule 7. A list of what may be shown, not of what may not: a new field (a phone under
    another name) has to be added here on purpose. The view answers with this same serializer."""
    page = ok_body(schema, '/appointments/public/{business_slug}/')
    team = follow(schema, page['properties']['professionals']['items'])
    assert set(team['properties']) == {'id', 'full_name', 'bio', 'photo_url', 'services'}
    assert set(page['properties']) == {'business', 'services', 'professionals'}


def test_the_invitation_page_names_who_invited_without_their_email(schema):
    page = ok_body(schema, '/invitations/{token}/')
    assert page['properties']['invited_by']['type'] == 'string'
    assert 'format' not in page['properties']['invited_by']


def test_errors_are_described_for_the_client(schema):
    responses = schema['paths']['/users/me/email/']['post']['responses']
    assert {'400', '429'} <= set(responses)


def reload_urls():
    clear_url_caches()
    importlib.reload(importlib.import_module(settings.ROOT_URLCONF))


def schema_urls_with(debug):
    found = []
    try:
        with override_settings(DEBUG=debug):
            reload_urls()
            for url in ('/api/schema/', '/api/docs/'):
                try:
                    resolve(url)
                    found.append(url)
                except Resolver404:
                    pass
    finally:
        reload_urls()  # back to the real setting, whatever happened, for the next tests
    return found


def test_the_description_is_only_served_while_developing():
    assert schema_urls_with(debug=True) == ['/api/schema/', '/api/docs/']
    assert schema_urls_with(debug=False) == []

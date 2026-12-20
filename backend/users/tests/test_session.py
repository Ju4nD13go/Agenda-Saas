"""The owner stays logged in, but the long-lived key is never readable by the page."""

import datetime as dt

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from core.factories import UserFactory

pytestmark = pytest.mark.django_db

PASSWORD = '-'.join(['tijeras', 'y', 'peine', '42'])
LOGIN, REFRESH, LOGOUT = '/api/auth/token/', '/api/auth/token/refresh/', '/api/auth/logout/'
COOKIE = settings.REFRESH_COOKIE_NAME


@pytest.fixture
def user():
    user = UserFactory(email='laura@example.com')
    user.set_password(PASSWORD)
    user.save()
    return user


@pytest.fixture
def owner(user):
    client = APIClient()
    response = client.post(LOGIN, {'email': user.email, 'password': PASSWORD}, format='json')
    assert response.status_code == 200
    client.login_response = response
    return client


def token_issued(user, ago):
    token = RefreshToken.for_user(user)
    issued = timezone.now() - ago
    token.set_iat(at_time=issued)
    token.set_exp(from_time=issued)
    return str(token)


def test_login_returns_only_the_short_key_in_the_body(owner):
    assert set(owner.login_response.data) == {'access'}


def test_refresh_key_travels_in_a_protected_cookie(owner):
    cookie = owner.login_response.cookies[COOKIE]
    assert cookie['httponly'] is True
    assert cookie['samesite'] == 'Strict'
    assert cookie['path'] == '/api/auth/'
    assert cookie['max-age'] == 30 * 24 * 3600


def test_cookie_is_https_only_when_configured(user, api_client, settings):
    settings.REFRESH_COOKIE_SECURE = True
    response = api_client.post(LOGIN, {'email': user.email, 'password': PASSWORD}, format='json')
    assert response.cookies[COOKIE]['secure'] is True


def test_short_key_lasts_15_minutes(owner):
    token = AccessToken(owner.login_response.data['access'])
    assert token['exp'] - token['iat'] == 15 * 60


def test_login_only_accepts_json(user, api_client):
    """A form on another website must not be able to log someone in."""
    response = api_client.post(LOGIN, {'email': user.email, 'password': PASSWORD})
    assert response.status_code == 415


def test_wrong_password_sets_no_cookie(user, api_client):
    response = api_client.post(LOGIN, {'email': user.email, 'password': 'x'}, format='json')
    assert response.status_code == 401
    assert COOKIE not in response.cookies


def test_session_renews_with_the_cookie(owner):
    response = owner.post(REFRESH)
    assert response.status_code == 200
    assert set(response.data) == {'access'}
    owner.credentials(HTTP_AUTHORIZATION=f'Bearer {response.data["access"]}')
    assert owner.get('/api/businesses/').status_code != 401


def test_reloading_twice_quickly_keeps_the_session(owner):
    """The answer to the first reload may never arrive, so the old cookie must still work."""
    before = owner.cookies[COOKIE].value
    owner.post(REFRESH)
    owner.cookies[COOKIE] = before
    assert owner.post(REFRESH).status_code == 200


def test_cookie_is_replaced_after_a_day_and_the_old_one_stops_working(user, api_client):
    old = token_issued(user, dt.timedelta(days=2))
    api_client.cookies[COOKIE] = old

    response = api_client.post(REFRESH)
    assert response.status_code == 200
    new = response.cookies[COOKIE]
    assert new.value != old
    assert new['max-age'] == 30 * 24 * 3600
    assert api_client.post(REFRESH).status_code == 200

    api_client.cookies[COOKIE] = old
    assert api_client.post(REFRESH).status_code == 401


def test_expired_session_asks_to_log_in_again(user, api_client):
    api_client.cookies[COOKIE] = token_issued(user, dt.timedelta(days=31))
    response = api_client.post(REFRESH)
    assert response.status_code == 401
    assert response.cookies[COOKIE]['max-age'] == 0


@pytest.mark.parametrize('value', [None, '', 'not-a-token'])
def test_refresh_without_a_valid_cookie(value, api_client):
    if value is not None:
        api_client.cookies[COOKIE] = value
    assert api_client.post(REFRESH).status_code == 401


def test_short_key_is_not_accepted_as_cookie(user, api_client):
    api_client.cookies[COOKIE] = str(AccessToken.for_user(user))
    assert api_client.post(REFRESH).status_code == 401


def test_refresh_key_in_the_body_is_ignored(user, api_client):
    body = {'refresh': str(RefreshToken.for_user(user))}
    assert api_client.post(REFRESH, body, format='json').status_code == 401


def test_logout_really_ends_the_session(owner):
    stolen = owner.cookies[COOKIE].value
    response = owner.post(LOGOUT)
    assert response.status_code == 204
    assert response.cookies[COOKIE]['max-age'] == 0
    assert response.cookies[COOKIE]['path'] == '/api/auth/'

    owner.cookies[COOKIE] = stolen
    assert owner.post(REFRESH).status_code == 401


@pytest.mark.parametrize('url', [LOGOUT, REFRESH])
def test_requests_without_a_cookie_write_nothing(url, api_client):
    """Anyone can call these: without a cookie they must not add rows to the database."""
    assert api_client.post(url).status_code in (204, 401)
    assert not OutstandingToken.objects.exists()
    assert not BlacklistedToken.objects.exists()


def test_the_database_never_keeps_the_token_itself(owner):
    owner.post(LOGOUT)
    assert OutstandingToken.objects.exists()
    assert set(OutstandingToken.objects.values_list('token', flat=True)) == {''}


def test_a_token_another_tab_replaced_does_not_delete_the_new_cookie(user, api_client):
    old = token_issued(user, dt.timedelta(days=2))
    api_client.cookies[COOKIE] = old
    assert api_client.post(REFRESH).status_code == 200  # first tab gets the new cookie

    second_tab = APIClient()
    second_tab.cookies[COOKIE] = old
    response = second_tab.post(REFRESH)
    assert response.status_code == 401
    assert COOKIE not in response.cookies  # the browser keeps the new cookie


def test_session_answers_are_never_cached(owner):
    for response in (owner.login_response, owner.post(REFRESH), owner.post(LOGOUT)):
        assert 'no-store' in response['Cache-Control']


def test_changing_the_password_ends_every_session(owner, user):
    access = owner.login_response.data['access']
    user.set_password('-'.join(['otra', 'clave', 'nueva', '77']))
    user.save()

    assert owner.post(REFRESH).status_code == 401
    owner.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
    assert owner.get('/api/businesses/').status_code == 401


def test_deactivated_user_cannot_renew(owner, user):
    user.is_active = False
    user.save()
    assert owner.post(REFRESH).status_code == 401


def test_deleted_user_cannot_renew(owner, user):
    user.delete()
    assert owner.post(REFRESH).status_code == 401

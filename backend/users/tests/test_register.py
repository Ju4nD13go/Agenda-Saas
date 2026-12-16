import pytest

from users.models import User

pytestmark = pytest.mark.django_db

# Joined at runtime so secret scanners don't mistake a made-up value for a real one
STRONG = '-'.join(['tijeras', 'y', 'peine', '42'])
DATA = {
    'email': 'laura.gomez@example.com',
    'first_name': 'Laura',
    'last_name': 'Gómez',
}


def register(api_client, password):
    return api_client.post('/api/users/register/', {**DATA, 'password': password}, format='json')


@pytest.mark.parametrize('password', ['12345678', 'password', '9081726354', 'laura.gomez'])
def test_weak_password_is_rejected(api_client, password):
    response = register(api_client, password)

    assert response.status_code == 400
    assert list(response.data) == ['password']
    assert not User.objects.exists()


def test_rejection_is_explained_in_spanish(api_client):
    message = ' '.join(register(api_client, '12345678').data['password'])

    assert 'contraseña' in message


def test_strong_password_is_accepted(api_client):
    assert register(api_client, STRONG).status_code == 201
    assert User.objects.get().check_password(STRONG)


def test_email_is_the_only_identifier_needed_to_log_in(api_client):
    """Phone keyboards capitalize the first letter, so case must not matter."""
    data = {**DATA, 'email': 'Laura.Gomez@Example.com', 'password': STRONG}
    assert api_client.post('/api/users/register/', data, format='json').status_code == 201
    assert User.objects.get().email == 'laura.gomez@example.com'

    for typed in ('laura.gomez@example.com', 'Laura.gomez@example.com'):
        login = api_client.post(
            '/api/auth/token/', {'email': typed, 'password': data['password']}, format='json'
        )
        assert login.status_code == 200


def test_account_created_with_capitals_before_this_rule_can_still_log_in(api_client):
    User.objects.create_user(username='old', email='Pedro@example.com', password=STRONG)

    login = api_client.post(
        '/api/auth/token/',
        {'email': 'pedro@example.com', 'password': STRONG},
        format='json',
    )

    assert login.status_code == 200


def test_repeated_email_explains_what_to_do(api_client):
    register(api_client, STRONG)
    repeated = {**DATA, 'email': DATA['email'].upper(), 'password': STRONG}

    response = api_client.post('/api/users/register/', repeated, format='json')

    assert response.status_code == 400
    assert response.data == {'email': ['Ya hay una cuenta con este correo. Inicia sesión.']}

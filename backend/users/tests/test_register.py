import pytest

from users.models import User

pytestmark = pytest.mark.django_db

DATA = {
    'email': 'laura.gomez@example.com',
    'username': 'lauragomez',
    'first_name': 'Laura',
    'last_name': 'Gómez',
}


def register(api_client, password):
    return api_client.post('/api/users/register/', {**DATA, 'password': password}, format='json')


@pytest.mark.parametrize('password', ['12345678', 'password', '9081726354', 'lauragomez'])
def test_weak_password_is_rejected(api_client, password):
    response = register(api_client, password)

    assert response.status_code == 400
    assert list(response.data) == ['password']
    assert not User.objects.exists()


def test_rejection_is_explained_in_spanish(api_client):
    message = ' '.join(register(api_client, '12345678').data['password'])

    assert 'contraseña' in message


def test_strong_password_is_accepted(api_client):
    assert register(api_client, 'tijeras-y-peine-42').status_code == 201
    assert User.objects.get().check_password('tijeras-y-peine-42')

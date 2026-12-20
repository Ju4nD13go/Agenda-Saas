"""Log in, renew and log out.

The browser gets two keys: a 15-minute access token in the response body, kept only in memory,
and a 30-day refresh token in a cookie that JavaScript cannot read.

The cookie needs no CSRF token: it is SameSite=Strict and limited to /api/auth/, and the login
only accepts JSON, which another website cannot send without CORS permission.

The refresh token is replaced at most once a day, and each replacement is valid for 30 more
days: someone who opens the app at least once a month stays logged in. Replacing it on every
renewal would log people out whenever an answer gets lost (two quick reloads on a slow phone).
"""

import datetime as dt

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

REFRESH_LIFETIME = settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME']
REPLACE_AFTER = dt.timedelta(days=1)
ENDED = 'Tu sesión terminó. Inicia sesión de nuevo.'


def set_refresh_cookie(response, token):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        str(token),
        max_age=REFRESH_LIFETIME,
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite='Strict',
    )


def clear_refresh_cookie(response):
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH, samesite='Strict'
    )


def session_ended(clear_cookie=True):
    response = Response({'detail': ENDED}, status=status.HTTP_401_UNAUTHORIZED)
    if clear_cookie:
        clear_refresh_cookie(response)
    return response


def is_replaced(raw):
    """A token another tab already swapped for a new one: the browser may now hold the new
    cookie, so this answer must not delete it."""
    try:
        # Only to read its id and decide whether to keep the cookie; never trusted otherwise
        jti = RefreshToken(raw, verify=False).get('jti')
    except TokenError:
        return False
    return bool(jti) and BlacklistedToken.objects.filter(token__jti=jti).exists()


@method_decorator(never_cache, name='dispatch')
class LoginView(TokenObtainPairView):
    parser_classes = [JSONParser]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        set_refresh_cookie(response, response.data.pop('refresh'))
        return response


@method_decorator(never_cache, name='dispatch')
class SessionView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class RefreshView(SessionView):
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            return session_ended(clear_cookie=False)
        try:
            token = RefreshToken(raw)
            # Same checks as any request: the user exists, is active and kept their password
            user = JWTAuthentication().get_user(token)
        except (TokenError, AuthenticationFailed):
            return session_ended(clear_cookie=not is_replaced(raw))

        issued = dt.datetime.fromtimestamp(token['iat'], tz=dt.UTC)
        if dt.datetime.now(tz=dt.UTC) - issued < REPLACE_AFTER:
            return Response({'access': str(token.access_token)})

        try:
            with transaction.atomic():
                # Two requests replacing the same token wait in line; the second sees it used
                OutstandingToken.objects.select_for_update().filter(jti=token['jti']).first()
                if BlacklistedToken.objects.filter(token__jti=token['jti']).exists():
                    return session_ended(clear_cookie=False)
                token.blacklist()
                replacement = RefreshToken.for_user(user)
        except IntegrityError:
            return session_ended(clear_cookie=False)
        response = Response({'access': str(replacement.access_token)})
        set_refresh_cookie(response, replacement)
        return response


class LogoutView(SessionView):
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass  # Already expired or closed
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response

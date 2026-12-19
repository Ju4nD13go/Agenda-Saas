"""Log in, renew and log out.

The browser gets two keys: a 15-minute access token in the response body, kept only in memory,
and a 30-day refresh token in a cookie that JavaScript cannot read.

The cookie needs no CSRF token: it is SameSite=Strict and limited to /api/auth/, and the login
only accepts JSON, which another website cannot send without CORS permission.
"""

import datetime as dt

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

REFRESH_LIFETIME = settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME']
# Replacing the cookie on every renewal would log people out when the answer gets lost,
# for example by reloading twice on a slow connection.
REPLACE_AFTER = dt.timedelta(days=1)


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


class LoginView(TokenObtainPairView):
    parser_classes = [JSONParser]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        set_refresh_cookie(response, response.data.pop('refresh'))
        return response


class SessionView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class RefreshView(SessionView):
    def post(self, request):
        try:
            token = RefreshToken(request.COOKIES.get(settings.REFRESH_COOKIE_NAME))
            # Same checks as any request: the user exists, is active and kept their password
            user = JWTAuthentication().get_user(token)
        except (TokenError, AuthenticationFailed):
            response = Response(
                {'detail': 'Tu sesión terminó. Inicia sesión de nuevo.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response

        issued = dt.datetime.fromtimestamp(token['iat'], tz=dt.UTC)
        if dt.datetime.now(tz=dt.UTC) - issued < REPLACE_AFTER:
            return Response({'access': str(token.access_token)})

        replacement = RefreshToken.for_user(user)
        token.blacklist()
        response = Response({'access': str(replacement.access_token)})
        set_refresh_cookie(response, replacement)
        return response


class LogoutView(SessionView):
    def post(self, request):
        try:
            RefreshToken(request.COOKIES.get(settings.REFRESH_COOKIE_NAME)).blacklist()
        except TokenError:
            pass  # Already expired or closed
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response

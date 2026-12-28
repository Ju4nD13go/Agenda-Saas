from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from businesses.views import invitation_accept, invitation_public
from users.session import LoginView, LogoutView, RefreshView
from users.views import password_forgot, password_reset

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/token/', LoginView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', RefreshView.as_view(), name='token_refresh'),
    path('api/auth/logout/', LogoutView.as_view(), name='logout'),
    path('api/auth/password/forgot/', password_forgot, name='password_forgot'),
    path('api/auth/password/reset/', password_reset, name='password_reset'),
    path('api/users/', include('users.urls')),
    path('api/businesses/', include('businesses.urls')),
    path('api/appointments/', include('appointments.urls')),
    # Public: the link sent to an invited professional
    path('api/invitations/<str:token>/', invitation_public, name='invitation_public'),
    path('api/invitations/<str:token>/accept/', invitation_accept, name='invitation_accept'),
]

if settings.DEBUG:
    # Only while developing: see and try the API in the browser. Production does not publish it;
    # the frontend reads the saved openapi.yaml instead.
    urlpatterns += [
        path('api/schema/', SpectacularAPIView.as_view(), name='api_schema'),
        path('api/docs/', SpectacularSwaggerView.as_view(url_name='api_schema'), name='api_docs'),
    ]

from django.contrib import admin
from django.urls import include, path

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

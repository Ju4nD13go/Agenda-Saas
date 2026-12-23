from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.register, name='register'),
    path('me/', views.me, name='users_me'),
    path('confirm-email/', views.confirm_email, name='confirm_email'),
    path('me/confirm-email/resend/', views.confirm_email_resend, name='confirm_email_resend'),
    path('me/email/', views.change_email, name='change_email'),
]

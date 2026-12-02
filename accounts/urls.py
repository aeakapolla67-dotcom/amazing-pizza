from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path(
        "login/",
        views.RateLimitedLoginView.as_view(),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(template_name="accounts/logout.html"),
        name="logout",
    ),
    # ใช้ custom password reset (รหัสยืนยันทางอีเมล) แทน Django built-in
    path("addresses/", views.address_list, name="address_list"),
    path("addresses/create/", views.address_create, name="address_create"),
    path("addresses/<int:pk>/edit/", views.address_edit, name="address_edit"),
    path("addresses/<int:pk>/delete/", views.address_delete, name="address_delete"),
    path("addresses/<int:pk>/set-default/", views.address_set_default, name="address_set_default"),
    path("notifications/", views.notification_settings, name="notification_settings"),
    path("api/districts/", views.get_districts_api, name="get_districts_api"),
    path("verify/<int:user_id>/", views.verify, name="verify"),
    path("resend-email/<int:user_id>/", views.resend_email_code, name="resend_email_code"),
    # Password reset with code verification
    path("password-reset-request/", views.password_reset_request, name="password_reset_request"),
    path("password-reset-verify/", views.password_reset_verify, name="password_reset_verify"),
    path("password-reset-change/", views.password_reset_change, name="password_reset_change"),
    # Password change (logged-in) with code verification
    path("password-change-request/", views.password_change_request, name="password_change_request"),
    path("password-change-verify/", views.password_change_verify, name="password_change_verify"),
    path("password-change-confirm/", views.password_change_confirm, name="password_change_confirm"),
]

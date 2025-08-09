from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    # Authentication URLs
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # Manager Authentication (separate, only accessible via direct URL)
    path("mgr-access-portal/", views.manager_login_view, name="manager_login"),
    # Profile URLs
    path("profile/", views.profile, name="profile"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
    # Security URLs
    path("change-password/", views.change_password, name="change_password"),
    path("security/", views.security_settings, name="security"),
    # Manager URLs
    path("manager/", views.manager_dashboard, name="manager_dashboard"),
    path("manager/users/", views.manager_users_list, name="manager_users_list"),
    path(
        "manager/users/<int:user_id>/",
        views.manager_user_detail,
        name="manager_user_detail",
    ),
    path(
        "manager/users/<int:user_id>/freeze/",
        views.manager_freeze_account,
        name="manager_freeze_account",
    ),
    path(
        "manager/users/<int:user_id>/reset-pin/",
        views.manager_reset_pin,
        name="manager_reset_pin",
    ),
    path("manager/export/", views.manager_export_users, name="manager_export_users"),
    path("settings/", views.settings_page, name="settings"),
]

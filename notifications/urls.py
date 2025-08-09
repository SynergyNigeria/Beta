from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    # Notification management
    path("", views.notification_list, name="notification_list"),
    path(
        "<uuid:notification_id>/", views.notification_detail, name="notification_detail"
    ),
    path("<uuid:notification_id>/read/", views.mark_as_read, name="mark_as_read"),
    path(
        "<uuid:notification_id>/delete/",
        views.delete_notification,
        name="delete_notification",
    ),
    # Notification preferences
    path("preferences/", views.notification_preferences, name="preferences"),
    # System notifications
    path("system/", views.system_notifications, name="system_notifications"),
]

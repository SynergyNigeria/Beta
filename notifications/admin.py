from django.contrib import admin
from django.utils.html import format_html
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin for Notification model"""

    list_display = (
        "user",
        "notification_type",
        "title",
        "message_preview",
        "is_read",
        "created_at",
    )
    list_filter = ("notification_type", "is_read", "created_at")
    search_fields = ("user__username", "user__full_name", "title", "message")
    readonly_fields = ("created_at",)

    fieldsets = (
        (
            "Notification Details",
            {"fields": ("user", "notification_type", "title", "message")},
        ),
        ("Status", {"fields": ("is_read", "created_at")}),
    )

    def message_preview(self, obj):
        """Display a preview of the message"""
        if obj.message:
            return obj.message[:50] + "..." if len(obj.message) > 50 else obj.message
        return "No message"

    message_preview.short_description = "Message Preview"

    actions = ["mark_as_read", "mark_as_unread"]

    def mark_as_read(self, request, queryset):
        """Mark selected notifications as read"""
        updated = queryset.update(is_read=True)
        self.message_user(request, f"{updated} notifications marked as read.")

    mark_as_read.short_description = "Mark selected notifications as read"

    def mark_as_unread(self, request, queryset):
        """Mark selected notifications as unread"""
        updated = queryset.update(is_read=False)
        self.message_user(request, f"{updated} notifications marked as unread.")

    mark_as_unread.short_description = "Mark selected notifications as unread"

from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid
from django.utils import timezone


class Notification(models.Model):
    """User notifications system"""

    NOTIFICATION_TYPES = [
        ("welcome", "Welcome"),
        ("security", "Security"),
        ("transaction", "Transaction"),
        ("card", "Card"),
        ("system", "System"),
        ("marketing", "Marketing"),
        ("support", "Customer Support"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    notification_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    # Content
    title = models.CharField(max_length=150)
    message = models.TextField()
    notification_type = models.CharField(max_length=15, choices=NOTIFICATION_TYPES)
    priority = models.CharField(
        max_length=10, choices=PRIORITY_CHOICES, default="medium"
    )

    # Metadata
    action_url = models.URLField(blank=True)  # Link to relevant page
    action_text = models.CharField(max_length=50, blank=True)  # Button text

    # Status
    is_read = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    # Delivery
    sent_via_email = models.BooleanField(default=False)
    sent_via_sms = models.BooleanField(default=False)
    sent_via_push = models.BooleanField(default=False)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    def mark_as_read(self):
        """Mark notification as read"""
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()

    def __str__(self):
        return f"{self.title} - {self.user.full_name}"

    class Meta:
        ordering = ["-created_at"]


class NotificationPreference(models.Model):
    """User preferences for notifications"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )

    # Email notifications
    email_transaction_alerts = models.BooleanField(default=True)
    email_security_alerts = models.BooleanField(default=True)
    email_card_alerts = models.BooleanField(default=True)
    email_marketing = models.BooleanField(default=False)
    email_system_updates = models.BooleanField(default=True)

    # SMS notifications
    sms_transaction_alerts = models.BooleanField(default=True)
    sms_security_alerts = models.BooleanField(default=True)
    sms_card_alerts = models.BooleanField(default=True)
    sms_marketing = models.BooleanField(default=False)

    # Push notifications
    push_transaction_alerts = models.BooleanField(default=True)
    push_security_alerts = models.BooleanField(default=True)
    push_card_alerts = models.BooleanField(default=True)
    push_marketing = models.BooleanField(default=False)
    push_system_updates = models.BooleanField(default=True)

    # Thresholds
    transaction_alert_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )  # Alert for all transactions if 0

    # Timing
    quiet_hours_start = models.TimeField(
        null=True, blank=True
    )  # Don't send notifications during these hours
    quiet_hours_end = models.TimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Notification preferences for {self.user.full_name}"


class SystemNotification(models.Model):
    """System-wide notifications (announcements, maintenance, etc.)"""

    NOTIFICATION_TYPES = [
        ("announcement", "Announcement"),
        ("maintenance", "Maintenance"),
        ("feature", "New Feature"),
        ("security", "Security Update"),
        ("policy", "Policy Update"),
    ]

    TARGET_AUDIENCES = [
        ("all", "All Users"),
        ("verified", "Verified Users Only"),
        ("unverified", "Unverified Users Only"),
        ("active", "Active Users Only"),
        ("vip", "VIP Users Only"),
    ]

    notification_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    # Content
    title = models.CharField(max_length=150)
    message = models.TextField()
    notification_type = models.CharField(max_length=15, choices=NOTIFICATION_TYPES)

    # Targeting
    target_audience = models.CharField(
        max_length=15, choices=TARGET_AUDIENCES, default="all"
    )

    # Scheduling
    is_active = models.BooleanField(default=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)

    # Metadata
    action_url = models.URLField(blank=True)
    action_text = models.CharField(max_length=50, blank=True)

    # Tracking
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"System: {self.title}"

    class Meta:
        ordering = ["-created_at"]


# Pre-defined notification templates for common scenarios
class NotificationTemplate(models.Model):
    """Templates for common notifications"""

    TEMPLATE_TYPES = [
        ("welcome", "Welcome Message"),
        ("verification", "Account Verification"),
        ("security_advice", "Security Advice"),
        ("customer_care", "Customer Care Info"),
        ("card_created", "Card Created"),
        ("transaction_success", "Transaction Successful"),
        ("transaction_failed", "Transaction Failed"),
        ("login_alert", "Login Alert"),
        ("password_changed", "Password Changed"),
    ]

    template_type = models.CharField(max_length=20, choices=TEMPLATE_TYPES, unique=True)
    title_template = models.CharField(max_length=150)
    message_template = models.TextField()

    # Placeholders that can be used: {user_name}, {amount}, {card_number}, {date}, etc.

    def __str__(self):
        return f"Template: {self.get_template_type_display()}"

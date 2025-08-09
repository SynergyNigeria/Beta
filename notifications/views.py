from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse


@login_required
def notification_list(request):
    """List all user notifications"""
    return HttpResponse("Notification list view - Coming soon!")


@login_required
def notification_detail(request, notification_id):
    """Notification detail view"""
    return HttpResponse(
        f"Notification detail view for {notification_id} - Coming soon!"
    )


@login_required
def mark_as_read(request, notification_id):
    """Mark notification as read"""
    return HttpResponse(f"Mark as read view for {notification_id} - Coming soon!")


@login_required
def delete_notification(request, notification_id):
    """Delete notification view"""
    return HttpResponse(
        f"Delete notification view for {notification_id} - Coming soon!"
    )


@login_required
def notification_preferences(request):
    """Notification preferences view"""
    return HttpResponse("Notification preferences view - Coming soon!")


@login_required
def system_notifications(request):
    """System notifications view"""
    return HttpResponse("System notifications view - Coming soon!")

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Wallet, Transaction


# Note: Main admin configurations are in accounts/admin.py
# This file contains additional banking-specific admin customizations


class TransactionInline(admin.TabularInline):
    """Inline transactions for wallet admin"""

    model = Transaction
    extra = 0
    readonly_fields = ("transaction_id", "created_at", "status")
    fields = ("transaction_type", "amount", "recipient_name", "status", "created_at")

    def has_add_permission(self, request, obj=None):
        return False  # Prevent adding transactions through admin

    def has_delete_permission(self, request, obj=None):
        return False  # Prevent deleting transactions through admin


# Additional admin customization for banking models if needed
class WalletAdminExtra(admin.ModelAdmin):
    """Extended wallet admin with transaction inline"""

    inlines = [TransactionInline]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("user")
            .prefetch_related("transactions")
        )


# You can uncomment these if you want separate banking admin registration
# admin.site.register(Wallet, WalletAdminExtra)
# admin.site.register(Transaction)

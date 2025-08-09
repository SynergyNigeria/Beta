from django.contrib import admin
from django.utils.html import format_html
from .models import Card


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    """Admin for Card model"""

    list_display = (
        "user",
        "card_type",
        "card_number_masked",
        "card_name",
        "status",
        "expiry_date",
        "created_at",
    )
    list_filter = ("card_type", "status", "card_brand", "expiry_date", "created_at")
    search_fields = (
        "user__username",
        "user__full_name",
        "card_name",
        "card_number",
        "cardholder_name",
    )
    readonly_fields = (
        "card_id",
        "card_number",
        "cvv",
        "created_at",
        "updated_at",
        "last_used",
    )

    fieldsets = (
        (
            "Card Information",
            {"fields": ("user", "wallet", "card_type", "card_name", "cardholder_name")},
        ),
        (
            "Card Details",
            {
                "fields": ("card_id", "card_number", "cvv", "expiry_date"),
                "classes": ("collapse",),
            },
        ),
        ("Status & Limits", {"fields": ("status", "daily_limit", "monthly_limit")}),
        (
            "Security & Features",
            {
                "fields": (
                    "is_contactless",
                    "pin_set",
                    "is_online_enabled",
                    "is_international_enabled",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at", "last_used"),
                "classes": ("collapse",),
            },
        ),
    )

    def card_number_masked(self, obj):
        """Display masked card number for security"""
        if obj.card_number:
            return f"****-****-****-{obj.card_number[-4:]}"
        return "No card number"

    card_number_masked.short_description = "Card Number"

    actions = ["activate_cards", "deactivate_cards", "block_cards", "unblock_cards"]

    def activate_cards(self, request, queryset):
        """Activate selected cards"""
        updated = queryset.update(status="active")
        self.message_user(request, f"{updated} cards activated.")

    activate_cards.short_description = "Activate selected cards"

    def deactivate_cards(self, request, queryset):
        """Deactivate selected cards"""
        updated = queryset.update(status="inactive")
        self.message_user(request, f"{updated} cards deactivated.")

    deactivate_cards.short_description = "Deactivate selected cards"

    def block_cards(self, request, queryset):
        """Block selected cards"""
        updated = queryset.update(status="blocked")
        self.message_user(request, f"{updated} cards blocked.")

    block_cards.short_description = "Block selected cards"

    def unblock_cards(self, request, queryset):
        """Unblock selected cards"""
        updated = queryset.update(status="active")
        self.message_user(request, f"{updated} cards unblocked.")

    unblock_cards.short_description = "Unblock selected cards"

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import CustomUser, ManagerProfile, UserProfile, LoginHistory
from banking.models import Wallet, Transaction
from cards.models import Card
from notifications.models import Notification


class WalletInline(admin.StackedInline):
    """Inline admin for Wallet"""

    model = Wallet
    extra = 0
    readonly_fields = ("wallet_id", "created_at", "updated_at", "last_transaction_date")
    fieldsets = (
        ("Balance Information", {"fields": ("balance", "currency", "wallet_id")}),
        ("Limits", {"fields": ("daily_limit", "monthly_limit")}),
        ("Status", {"fields": ("is_active", "is_frozen", "freeze_reason")}),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at", "last_transaction_date"),
                "classes": ("collapse",),
            },
        ),
    )


class UserProfileInline(admin.StackedInline):
    """Inline admin for UserProfile"""

    model = UserProfile
    extra = 0
    fieldsets = (
        (
            "Personal Preferences",
            {
                "fields": (
                    "avatar",
                    "bio",
                    "preferred_language",
                    "preferred_currency",
                    "timezone",
                )
            },
        ),
        (
            "Security Settings",
            {
                "fields": (
                    "two_factor_enabled",
                    "biometric_enabled",
                    "login_notifications",
                    "transaction_notifications",
                )
            },
        ),
    )


class ManagerProfileInline(admin.StackedInline):
    """Inline admin for ManagerProfile"""

    model = ManagerProfile
    extra = 0
    readonly_fields = ("last_activity", "total_users_managed")
    fieldsets = (
        ("Manager Information", {"fields": ("department", "employee_id")}),
        (
            "Permissions",
            {
                "fields": (
                    "can_view_all_users",
                    "can_view_balances",
                    "can_freeze_accounts",
                    "can_reset_pins",
                    "can_view_transactions",
                )
            },
        ),
        (
            "Activity",
            {
                "fields": ("last_activity", "total_users_managed"),
                "classes": ("collapse",),
            },
        ),
    )


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Enhanced admin for CustomUser"""

    inlines = [UserProfileInline, WalletInline]

    # Display in list view
    list_display = (
        "username",
        "full_name",
        "email",
        "account_number",
        "customer_id_pin",
        "phone_number",
        "wallet_balance_display",
        "is_verified",
        "is_active_account",
        "is_manager",
        "created_at",
    )

    list_filter = (
        "is_verified",
        "is_active_account",
        "is_manager",
        "is_staff",
        "is_superuser",
        "id_type",
        "marketing_consent",
        "created_at",
        "last_login",
    )

    search_fields = (
        "username",
        "email",
        "full_name",
        "phone_number",
        "account_number",
        "customer_id_pin",
        "id_number",
    )

    readonly_fields = (
        "account_number",
        "customer_id_pin",
        "created_at",
        "updated_at",
        "last_login",
        "date_joined",
        "wallet_balance_display",
        "total_transactions_display",
        "last_login_ip",
    )

    # Organize fields in sections
    fieldsets = (
        ("Authentication", {"fields": ("username", "password", "email")}),
        (
            "Personal Information",
            {"fields": ("full_name", "phone_number", "date_of_birth", "address")},
        ),
        ("Identification", {"fields": ("id_type", "id_number")}),
        (
            "Banking Information",
            {
                "fields": (
                    "account_number",
                    "customer_id_pin",
                    "wallet_balance_display",
                    "total_transactions_display",
                ),
            },
        ),
        (
            "Account Status",
            {
                "fields": (
                    "is_verified",
                    "is_active_account",
                    "is_manager",
                    "marketing_consent",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                    "last_login",
                    "date_joined",
                    "last_login_ip",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    # Add fieldset for creating new users
    add_fieldsets = (
        (
            "Required Information",
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "email",
                    "password1",
                    "password2",
                    "full_name",
                    "phone_number",
                    "date_of_birth",
                    "address",
                    "id_type",
                    "id_number",
                ),
            },
        ),
        (
            "Account Settings",
            {
                "fields": ("is_verified", "is_active_account", "is_manager"),
                "classes": ("collapse",),
            },
        ),
    )

    # Custom methods for display
    def wallet_balance_display(self, obj):
        """Display wallet balance with formatting"""
        try:
            # Check if user has a wallet
            if hasattr(obj, "wallet"):
                balance = obj.wallet.balance
                if balance > 0:
                    return format_html(
                        '<span style="color: green; font-weight: bold;">${}</span>',
                        f"{balance:,.2f}",
                    )
                else:
                    return format_html('<span style="color: #666;">$0.00</span>')
            else:
                return format_html('<span style="color: red;">No Wallet</span>')
        except Exception as e:
            return format_html('<span style="color: gray;">Error: {}</span>', str(e))

    wallet_balance_display.short_description = "Wallet Balance"

    def total_transactions_display(self, obj):
        """Display total number of transactions"""
        try:
            count = Transaction.objects.filter(user=obj).count()
            if count > 0:
                url = (
                    reverse("admin:banking_transaction_changelist")
                    + f"?user__id__exact={obj.id}"
                )
                return format_html(
                    '<a href="{}" style="font-weight: bold;">{} transactions</a>',
                    url,
                    count,
                )
            else:
                return "No transactions"
        except:
            return "0 transactions"

    total_transactions_display.short_description = "Total Transactions"

    # Add manager inline for manager users
    def get_inlines(self, request, obj):
        inlines = [UserProfileInline, WalletInline]
        if obj and obj.is_manager:
            inlines.append(ManagerProfileInline)
        return inlines

    # Custom actions
    actions = [
        "verify_users",
        "unverify_users",
        "activate_accounts",
        "deactivate_accounts",
        "make_manager",
    ]

    def verify_users(self, request, queryset):
        """Mark selected users as verified"""
        updated = queryset.update(is_verified=True)
        self.message_user(request, f"{updated} users marked as verified.")

    verify_users.short_description = "Mark selected users as verified"

    def unverify_users(self, request, queryset):
        """Mark selected users as unverified"""
        updated = queryset.update(is_verified=False)
        self.message_user(request, f"{updated} users marked as unverified.")

    unverify_users.short_description = "Mark selected users as unverified"

    def activate_accounts(self, request, queryset):
        """Activate selected user accounts"""
        updated = queryset.update(is_active_account=True)
        self.message_user(request, f"{updated} accounts activated.")

    activate_accounts.short_description = "Activate selected accounts"

    def deactivate_accounts(self, request, queryset):
        """Deactivate selected user accounts"""
        updated = queryset.update(is_active_account=False)
        self.message_user(request, f"{updated} accounts deactivated.")

    deactivate_accounts.short_description = "Deactivate selected accounts"

    def make_manager(self, request, queryset):
        """Convert selected users to managers"""
        updated = queryset.update(is_manager=True, is_staff=True)
        self.message_user(request, f"{updated} users converted to managers.")

    make_manager.short_description = "Convert selected users to managers"


@admin.register(ManagerProfile)
class ManagerProfileAdmin(admin.ModelAdmin):
    """Admin for ManagerProfile"""

    list_display = (
        "user",
        "department",
        "employee_id",
        "permissions_summary",
        "total_users_managed",
        "last_activity",
    )
    list_filter = (
        "department",
        "can_view_all_users",
        "can_view_balances",
        "can_freeze_accounts",
        "can_reset_pins",
        "can_view_transactions",
    )
    search_fields = ("user__full_name", "user__username", "employee_id", "department")
    readonly_fields = ("last_activity", "total_users_managed")

    fieldsets = (
        ("Manager Information", {"fields": ("user", "department", "employee_id")}),
        (
            "Permissions",
            {
                "fields": (
                    "can_view_all_users",
                    "can_view_balances",
                    "can_freeze_accounts",
                    "can_reset_pins",
                    "can_view_transactions",
                )
            },
        ),
        (
            "Activity Tracking",
            {
                "fields": ("last_activity", "total_users_managed"),
                "classes": ("collapse",),
            },
        ),
    )

    def permissions_summary(self, obj):
        """Display summary of permissions"""
        permissions = []
        if obj.can_view_all_users:
            permissions.append("View Users")
        if obj.can_view_balances:
            permissions.append("View Balances")
        if obj.can_freeze_accounts:
            permissions.append("Freeze Accounts")
        if obj.can_reset_pins:
            permissions.append("Reset PINs")
        if obj.can_view_transactions:
            permissions.append("View Transactions")

        return ", ".join(permissions) if permissions else "No special permissions"

    permissions_summary.short_description = "Permissions"


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """Admin for UserProfile"""

    list_display = (
        "user",
        "preferred_language",
        "preferred_currency",
        "timezone",
        "security_features_enabled",
    )
    list_filter = (
        "preferred_language",
        "preferred_currency",
        "two_factor_enabled",
        "biometric_enabled",
        "login_notifications",
        "transaction_notifications",
    )
    search_fields = ("user__full_name", "user__username", "bio")

    fieldsets = (
        ("User", {"fields": ("user",)}),
        (
            "Personal Preferences",
            {
                "fields": (
                    "avatar",
                    "bio",
                    "preferred_language",
                    "preferred_currency",
                    "timezone",
                )
            },
        ),
        (
            "Security Settings",
            {
                "fields": (
                    "two_factor_enabled",
                    "biometric_enabled",
                    "login_notifications",
                    "transaction_notifications",
                )
            },
        ),
    )

    def security_features_enabled(self, obj):
        """Display enabled security features"""
        features = []
        if obj.two_factor_enabled:
            features.append("2FA")
        if obj.biometric_enabled:
            features.append("Biometric")
        if obj.login_notifications:
            features.append("Login Alerts")
        if obj.transaction_notifications:
            features.append("Transaction Alerts")

        return ", ".join(features) if features else "Basic security"

    security_features_enabled.short_description = "Security Features"


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    """Admin for LoginHistory"""

    list_display = (
        "user",
        "ip_address",
        "location",
        "login_time",
        "logout_time",
        "session_duration",
        "is_successful",
    )
    list_filter = ("is_successful", "login_time", "location")
    search_fields = ("user__username", "user__full_name", "ip_address", "location")
    readonly_fields = ("session_duration",)
    date_hierarchy = "login_time"

    fieldsets = (
        ("User Information", {"fields": ("user", "is_successful")}),
        ("Session Details", {"fields": ("ip_address", "user_agent", "location")}),
        ("Timing", {"fields": ("login_time", "logout_time", "session_duration")}),
    )


# Register banking models for comprehensive user management
@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    """Admin for Wallet"""

    list_display = (
        "user",
        "balance",
        "currency",
        "daily_limit",
        "monthly_limit",
        "is_active",
        "is_frozen",
        "last_transaction_date",
    )
    list_filter = ("currency", "is_active", "is_frozen", "created_at")
    search_fields = ("user__username", "user__full_name", "user__account_number")
    readonly_fields = ("wallet_id", "created_at", "updated_at", "last_transaction_date")

    fieldsets = (
        ("User", {"fields": ("user",)}),
        ("Balance Information", {"fields": ("balance", "currency", "wallet_id")}),
        ("Limits", {"fields": ("daily_limit", "monthly_limit")}),
        ("Status", {"fields": ("is_active", "is_frozen", "freeze_reason")}),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at", "last_transaction_date"),
                "classes": ("collapse",),
            },
        ),
    )

    actions = [
        "freeze_wallets",
        "unfreeze_wallets",
        "activate_wallets",
        "deactivate_wallets",
    ]

    def freeze_wallets(self, request, queryset):
        """Freeze selected wallets"""
        updated = queryset.update(is_frozen=True, freeze_reason="Frozen by admin")
        self.message_user(request, f"{updated} wallets frozen.")

    freeze_wallets.short_description = "Freeze selected wallets"

    def unfreeze_wallets(self, request, queryset):
        """Unfreeze selected wallets"""
        updated = queryset.update(is_frozen=False, freeze_reason="")
        self.message_user(request, f"{updated} wallets unfrozen.")

    unfreeze_wallets.short_description = "Unfreeze selected wallets"

    def activate_wallets(self, request, queryset):
        """Activate selected wallets"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} wallets activated.")

    activate_wallets.short_description = "Activate selected wallets"

    def deactivate_wallets(self, request, queryset):
        """Deactivate selected wallets"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} wallets deactivated.")

    deactivate_wallets.short_description = "Deactivate selected wallets"


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Admin for Transaction"""

    list_display = (
        "transaction_id",
        "user",
        "transaction_type",
        "amount",
        "status",
        "recipient_name",
        "created_at",
        "completed_at",
    )
    list_filter = (
        "transaction_type",
        "status",
        "pin_verified",
        "created_at",
        "completed_at",
    )
    search_fields = (
        "user__username",
        "user__full_name",
        "recipient_name",
        "recipient_account",
        "description",
        "transaction_id",
    )
    readonly_fields = (
        "transaction_id",
        "reference_number",
        "created_at",
        "completed_at",
    )
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Transaction Information",
            {
                "fields": (
                    "transaction_id",
                    "user",
                    "wallet",
                    "transaction_type",
                    "amount",
                )
            },
        ),
        (
            "Recipient Information",
            {"fields": ("recipient_account", "recipient_name", "description")},
        ),
        (
            "Status & Verification",
            {"fields": ("status", "pin_verified", "reference_number")},
        ),
        (
            "Balance Information",
            {"fields": ("balance_before", "balance_after"), "classes": ("collapse",)},
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at", "completed_at"),
                "classes": ("collapse",),
            },
        ),
    )


# Customize admin site
admin.site.site_header = "Beta Bank Administration"
admin.site.site_title = "Beta Bank Admin"
admin.site.index_title = "Welcome to Beta Bank Administration"

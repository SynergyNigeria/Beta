from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils import timezone
import uuid


class CustomUserManager(UserManager):
    """Custom user manager with additional methods"""

    def create_user(self, username, email=None, password=None, **extra_fields):
        """Create and save a regular user with the given username, email, and password."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        # Set default values for required fields if not provided
        extra_fields.setdefault("full_name", username)
        extra_fields.setdefault("phone_number", "")
        extra_fields.setdefault("address", "")
        extra_fields.setdefault("id_type", "OTHER")
        extra_fields.setdefault("id_number", "")
        extra_fields.setdefault("date_of_birth", timezone.now().date())

        return super().create_user(username, email, password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        """Create and save a superuser with the given username, email, and password."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        # Set default values for required fields if not provided
        extra_fields.setdefault("full_name", f"Admin {username}")
        extra_fields.setdefault("phone_number", "+1234567890")
        extra_fields.setdefault("address", "Admin Address")
        extra_fields.setdefault("id_type", "OTHER")
        extra_fields.setdefault("id_number", "ADMIN001")
        extra_fields.setdefault("date_of_birth", timezone.datetime(1990, 1, 1).date())

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(username, email, password, **extra_fields)

    def create_manager(self, username, email, password, **extra_fields):
        """Create a manager user with special permissions"""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_manager", True)

        if not extra_fields.get("is_staff"):
            raise ValueError("Manager must have is_staff=True.")

        return self.create_user(username, email, password, **extra_fields)

    def get_all_users_for_manager(self):
        """Get all users with their wallet balances for manager view"""
        from banking.models import Wallet

        users = self.select_related("profile")
        return users


class CustomUser(AbstractUser):
    """Extended User model with banking-specific fields"""

    # Personal Information
    full_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20, unique=True)
    date_of_birth = models.DateField()
    address = models.TextField()

    # Identification
    id_type = models.CharField(
        max_length=20,
        choices=[
            ("passport", "Passport"),
            ("driver_license", "Driver's License"),
            ("national_id", "National ID"),
            ("ssn", "Social Security Number"),
        ],
    )
    id_number = models.CharField(max_length=50)

    # Account Status
    is_verified = models.BooleanField(default=False)
    is_active_account = models.BooleanField(default=True)
    is_manager = models.BooleanField(default=False)  # Flag for manager users
    account_number = models.CharField(max_length=12, unique=True, blank=True)
    customer_id_pin = models.CharField(
        max_length=6, unique=True, blank=True
    )  # 6-digit unique PIN

    # Marketing preferences
    marketing_consent = models.BooleanField(default=False)

    # Fix the reverse accessor conflicts
    groups = models.ManyToManyField(
        "auth.Group",
        verbose_name="groups",
        blank=True,
        help_text="The groups this user belongs to.",
        related_name="custom_user_set",
        related_query_name="custom_user",
    )
    user_permissions = models.ManyToManyField(
        "auth.Permission",
        verbose_name="user permissions",
        blank=True,
        help_text="Specific permissions for this user.",
        related_name="custom_user_set",
        related_query_name="custom_user",
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    # Use custom manager
    objects = CustomUserManager()

    def save(self, *args, **kwargs):
        if not self.account_number:
            # Generate unique 12-digit account number
            import random

            while True:
                account_num = "".join([str(random.randint(0, 9)) for _ in range(12)])
                if not CustomUser.objects.filter(account_number=account_num).exists():
                    self.account_number = account_num
                    break

        if not self.customer_id_pin:
            # Generate unique 6-digit CustomerID pin
            import random

            while True:
                pin = "".join([str(random.randint(0, 9)) for _ in range(6)])
                if not CustomUser.objects.filter(customer_id_pin=pin).exists():
                    self.customer_id_pin = pin
                    break

        super().save(*args, **kwargs)

    def get_wallet_balance(self):
        """Get user's current wallet balance"""
        try:
            return self.wallet.balance if hasattr(self, "wallet") else 0
        except:
            return 0

    def verify_customer_pin(self, entered_pin):
        """Verify the customer ID pin for transactions"""
        return self.customer_id_pin == entered_pin

    def __str__(self):
        return f"{self.full_name} ({self.account_number})"

    class Meta:
        db_table = "accounts_user"


class ManagerProfile(models.Model):
    """Profile for manager users with additional permissions and data"""

    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name="manager_profile"
    )
    department = models.CharField(max_length=100, default="Customer Service")
    employee_id = models.CharField(max_length=20, unique=True)

    # Permissions
    can_view_all_users = models.BooleanField(default=True)
    can_view_balances = models.BooleanField(default=True)
    can_freeze_accounts = models.BooleanField(default=False)
    can_reset_pins = models.BooleanField(default=False)
    can_view_transactions = models.BooleanField(default=True)

    # Activity tracking
    last_activity = models.DateTimeField(auto_now=True)
    total_users_managed = models.IntegerField(default=0)

    def __str__(self):
        return f"Manager: {self.user.full_name} ({self.employee_id})"

    class Meta:
        db_table = "accounts_manager_profile"


class UserProfile(models.Model):
    """Additional user profile information"""

    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name="profile"
    )
    avatar = models.URLField(
        blank=True
    )  # Changed from ImageField to avoid Pillow dependency
    bio = models.TextField(max_length=500, blank=True)
    preferred_language = models.CharField(max_length=10, default="en")
    preferred_currency = models.CharField(max_length=3, default="USD")
    timezone = models.CharField(max_length=50, default="UTC")

    # Security Settings
    two_factor_enabled = models.BooleanField(default=False)
    biometric_enabled = models.BooleanField(default=False)
    login_notifications = models.BooleanField(default=True)
    transaction_notifications = models.BooleanField(default=True)

    def __str__(self):
        return f"Profile of {self.user.full_name}"


class LoginHistory(models.Model):
    """Track user login history for security"""

    user = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, related_name="login_history"
    )
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    location = models.CharField(max_length=100, blank=True)
    login_time = models.DateTimeField(auto_now_add=True)
    logout_time = models.DateTimeField(null=True, blank=True)
    session_duration = models.DurationField(null=True, blank=True)
    is_successful = models.BooleanField(default=True)

    class Meta:
        ordering = ["-login_time"]

    def __str__(self):
        return f"{self.user.username} - {self.login_time}"

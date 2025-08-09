from django.db import models
from django.conf import settings
from decimal import Decimal
import uuid
import random
import string
from datetime import datetime, timedelta


class Card(models.Model):
    """Base card model for both virtual and physical cards"""

    CARD_TYPES = [
        ("virtual", "Virtual Card"),
        ("physical", "Physical Card"),
    ]

    CARD_STATUS = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("blocked", "Blocked"),
        ("expired", "Expired"),
        ("lost", "Lost"),
        ("stolen", "Stolen"),
    ]

    CARD_BRANDS = [
        ("visa", "Visa"),
        ("mastercard", "Mastercard"),
        ("amex", "American Express"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cards"
    )
    wallet = models.ForeignKey(
        "banking.Wallet", on_delete=models.CASCADE, related_name="cards"
    )

    # Card identification
    card_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    card_number = models.CharField(
        max_length=19, unique=True, blank=True
    )  # 16 digits with spaces
    card_number_masked = models.CharField(
        max_length=19, blank=True
    )  # **** **** **** 1234
    cvv = models.CharField(max_length=4, blank=True)

    # Card details
    card_type = models.CharField(max_length=10, choices=CARD_TYPES)
    card_brand = models.CharField(max_length=15, choices=CARD_BRANDS, default="visa")
    card_name = models.CharField(max_length=100)  # Custom name by user
    cardholder_name = models.CharField(max_length=150)

    # Dates
    issue_date = models.DateField(auto_now_add=True)
    expiry_date = models.DateField()

    # Status and limits
    status = models.CharField(max_length=10, choices=CARD_STATUS, default="active")
    daily_limit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("5000.00")
    )
    monthly_limit = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("50000.00")
    )

    # Physical card specific
    is_contactless = models.BooleanField(default=True)
    pin_set = models.BooleanField(default=False)

    # Security
    is_online_enabled = models.BooleanField(default=True)
    is_international_enabled = models.BooleanField(default=False)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_used = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.card_number:
            self.generate_card_number()
        if not self.cvv:
            self.generate_cvv()
        if not self.expiry_date:
            self.expiry_date = datetime.now().date() + timedelta(
                days=365 * 5
            )  # 5 years
        if not self.card_number_masked:
            self.generate_masked_number()
        if not self.cardholder_name:
            self.cardholder_name = self.user.full_name.upper()
        super().save(*args, **kwargs)

    def generate_card_number(self):
        """Generate a valid 16-digit card number"""
        # BIN ranges for different card brands
        bin_ranges = {
            "visa": ["4"],
            "mastercard": ["5"],
            "amex": ["34", "37"],
        }

        prefix = random.choice(bin_ranges[self.card_brand])

        # Generate remaining digits
        remaining_length = 16 - len(prefix) - 1  # -1 for checksum
        remaining_digits = "".join(
            [str(random.randint(0, 9)) for _ in range(remaining_length)]
        )

        # Combine prefix and remaining digits
        card_num = prefix + remaining_digits

        # Calculate Luhn checksum
        checksum = self.calculate_luhn_checksum(card_num)
        card_num += str(checksum)

        # Format with spaces
        self.card_number = (
            f"{card_num[:4]} {card_num[4:8]} {card_num[8:12]} {card_num[12:]}"
        )

    def generate_cvv(self):
        """Generate CVV"""
        length = 4 if self.card_brand == "amex" else 3
        self.cvv = "".join([str(random.randint(0, 9)) for _ in range(length)])

    def generate_masked_number(self):
        """Generate masked card number"""
        if self.card_number:
            parts = self.card_number.split(" ")
            self.card_number_masked = f"**** **** **** {parts[-1]}"

    def calculate_luhn_checksum(self, card_number):
        """Calculate Luhn algorithm checksum"""
        digits = [int(d) for d in card_number]
        for i in range(len(digits) - 2, -1, -2):
            digits[i] *= 2
            if digits[i] > 9:
                digits[i] -= 9
        return (10 - sum(digits) % 10) % 10

    def block_card(self, reason="User requested"):
        """Block the card"""
        self.status = "blocked"
        self.save()
        # Create notification
        from notifications.models import Notification

        Notification.objects.create(
            user=self.user,
            title="Card Blocked",
            message=f"Your {self.card_type} card ending in {self.card_number[-4:]} has been blocked. Reason: {reason}",
            notification_type="security",
        )

    def unblock_card(self):
        """Unblock the card"""
        self.status = "active"
        self.save()

    def __str__(self):
        return f"{self.card_type.title()} Card - {self.card_number_masked}"

    class Meta:
        ordering = ["-created_at"]


class CardTransaction(models.Model):
    """Card-specific transactions"""

    TRANSACTION_TYPES = [
        ("purchase", "Purchase"),
        ("withdrawal", "ATM Withdrawal"),
        ("refund", "Refund"),
        ("reversal", "Reversal"),
    ]

    card = models.ForeignKey(
        Card, on_delete=models.CASCADE, related_name="card_transactions"
    )
    transaction_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    # Transaction details
    transaction_type = models.CharField(max_length=15, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")

    # Merchant details
    merchant_name = models.CharField(max_length=150)
    merchant_category = models.CharField(max_length=50, blank=True)
    merchant_location = models.CharField(max_length=100, blank=True)

    # Transaction metadata
    authorization_code = models.CharField(max_length=20, blank=True)
    is_online = models.BooleanField(default=True)
    is_international = models.BooleanField(default=False)

    # Status
    status = models.CharField(max_length=15, default="completed")

    # Timestamps
    transaction_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.card.card_number_masked} - {self.merchant_name} - ${self.amount}"

    class Meta:
        ordering = ["-transaction_date"]


class CardSettings(models.Model):
    """User preferences for card usage"""

    card = models.OneToOneField(Card, on_delete=models.CASCADE, related_name="settings")

    # Spending controls
    daily_spending_limit = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    monthly_spending_limit = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )

    # Transaction types
    allow_online_purchases = models.BooleanField(default=True)
    allow_international_purchases = models.BooleanField(default=False)
    allow_atm_withdrawals = models.BooleanField(default=True)
    allow_contactless = models.BooleanField(default=True)

    # Notifications
    notify_on_transaction = models.BooleanField(default=True)
    notify_on_large_transaction = models.BooleanField(default=True)
    large_transaction_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("500.00")
    )

    # Security
    require_pin_for_online = models.BooleanField(default=False)
    auto_lock_after_failed_attempts = models.BooleanField(default=True)
    max_failed_attempts = models.IntegerField(default=3)

    def __str__(self):
        return f"Settings for {self.card.card_number_masked}"

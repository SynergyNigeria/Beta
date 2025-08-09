from django.db import models
from django.conf import settings
from decimal import Decimal
import uuid


class Wallet(models.Model):
    """User's main wallet/account"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet"
    )
    wallet_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    balance = models.DecimalField(
        max_digits=15, decimal_places=2, default=Decimal("0.00")
    )
    currency = models.CharField(max_length=3, default="USD")

    # Account limits
    daily_limit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("10000.00")
    )
    monthly_limit = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("50000.00")
    )

    # Status
    is_active = models.BooleanField(default=True)
    is_frozen = models.BooleanField(default=False)
    freeze_reason = models.CharField(max_length=200, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_transaction_date = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Wallet of {self.user.full_name} - Balance: ${self.balance}"

    def can_debit(self, amount):
        """Check if wallet has sufficient balance for debit"""
        return self.balance >= amount and self.is_active and not self.is_frozen

    def debit(self, amount, description=""):
        """Debit amount from wallet"""
        if self.can_debit(amount):
            self.balance -= amount
            self.save()
            return True
        return False

    def credit(self, amount, description=""):
        """Credit amount to wallet"""
        if self.is_active and not self.is_frozen:
            self.balance += amount
            self.save()
            return True
        return False


class Transaction(models.Model):
    """All financial transactions"""

    TRANSACTION_TYPES = [
        ("deposit", "Deposit"),
        ("withdrawal", "Withdrawal"),
        ("transfer_sent", "Transfer Sent"),
        ("transfer_received", "Transfer Received"),
        ("payment", "Payment"),
        ("refund", "Refund"),
        ("fee", "Fee"),
        ("interest", "Interest"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
        ("reversed", "Reversed"),
    ]

    transaction_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions"
    )
    wallet = models.ForeignKey(
        Wallet, on_delete=models.CASCADE, related_name="transactions"
    )

    # Transaction details
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    description = models.CharField(max_length=255)

    # Related information
    recipient_account = models.CharField(max_length=50, blank=True)  # For transfers
    recipient_name = models.CharField(max_length=150, blank=True)
    reference_number = models.CharField(max_length=50, blank=True)

    # Status and tracking
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default="pending")
    fee_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    # Security - PIN verification required for transactions
    pin_verified = models.BooleanField(default=False)
    pin_verification_attempts = models.IntegerField(default=0)
    pin_locked = models.BooleanField(default=False)

    # Balance tracking
    balance_before = models.DecimalField(max_digits=15, decimal_places=2)
    balance_after = models.DecimalField(max_digits=15, decimal_places=2)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def verify_pin(self, entered_pin):
        """Verify user's CustomerID PIN for transaction"""
        if self.pin_locked:
            return False, "PIN is locked due to multiple failed attempts"

        if self.user.verify_customer_pin(entered_pin):
            self.pin_verified = True
            self.pin_verification_attempts = 0  # Reset attempts on success
            self.save()
            return True, "PIN verified successfully"
        else:
            self.pin_verification_attempts += 1
            if self.pin_verification_attempts >= 3:
                self.pin_locked = True
            self.save()
            return False, f"Invalid PIN. Attempts: {self.pin_verification_attempts}/3"

    def can_proceed(self):
        """Check if transaction can proceed (PIN verified and not locked)"""
        return self.pin_verified and not self.pin_locked and self.status == "pending"

    def __str__(self):
        return f"{self.transaction_type} - ${self.amount} - {self.status}"


class TransactionLimit(models.Model):
    """User-specific transaction limits"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transaction_limits",
    )

    # Daily limits
    daily_withdrawal_limit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("5000.00")
    )
    daily_transfer_limit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("10000.00")
    )
    daily_payment_limit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("5000.00")
    )

    # Monthly limits
    monthly_withdrawal_limit = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("50000.00")
    )
    monthly_transfer_limit = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("100000.00")
    )

    # Transaction count limits
    daily_transaction_count = models.IntegerField(default=50)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Limits for {self.user.full_name}"

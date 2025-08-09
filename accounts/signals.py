from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import CustomUser, UserProfile
from banking.models import Wallet
from cards.models import Card
from notifications.models import (
    Notification,
    NotificationPreference,
    NotificationTemplate,
)


@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    """Create user profile when a new user is created"""
    if created:
        UserProfile.objects.create(user=instance)


@receiver(post_save, sender=CustomUser)
def create_wallet_for_new_user(sender, instance, created, **kwargs):
    """Create a wallet with zero balance for new users"""
    if created:
        Wallet.objects.create(
            user=instance, balance=0.00, currency="NGN"  # Default to Nigerian Naira
        )


@receiver(post_save, sender=CustomUser)
def create_cards_for_new_user(sender, instance, created, **kwargs):
    """Create virtual and physical cards for new users"""
    if created:
        # Get the user's wallet first
        try:
            wallet = instance.wallet
        except:
            # Create wallet if it doesn't exist
            from banking.models import Wallet

            wallet = Wallet.objects.create(user=instance, balance=0.00, currency="NGN")

        # Create virtual card (immediately active)
        Card.objects.create(
            user=instance,
            wallet=wallet,
            card_type="virtual",
            status="active",
            card_name="Virtual Card",
        )

        # Create physical card (pending delivery)
        Card.objects.create(
            user=instance,
            wallet=wallet,
            card_type="physical",
            status="inactive",
            card_name="Physical Card",
        )


@receiver(post_save, sender=CustomUser)
def create_notification_preferences(sender, instance, created, **kwargs):
    """Create notification preferences for new users"""
    if created:
        NotificationPreference.objects.create(user=instance)


@receiver(post_save, sender=CustomUser)
def send_welcome_notifications(sender, instance, created, **kwargs):
    """Send welcome notifications and important information to new users"""
    if created:
        # Welcome notification
        Notification.objects.create(
            user=instance,
            title=f"Welcome to BetaBank, {instance.first_name}!",
            message="Thank you for joining BetaBank! Your account has been successfully created. "
            "We've set up your wallet with zero balance and created your virtual card. "
            "Your physical card will be delivered within 7-10 business days.",
            notification_type="welcome",
            priority="high",
            action_url="/dashboard/",
            action_text="Go to Dashboard",
        )

        # Security advice notification
        Notification.objects.create(
            user=instance,
            title="Important Security Tips",
            message="Keep your account secure: Never share your login details with anyone. "
            "Always log out after using public computers. Enable two-factor authentication "
            "in your security settings for extra protection.",
            notification_type="security",
            priority="high",
            action_url="/settings/security/",
            action_text="Security Settings",
        )

        # Customer care notification
        Notification.objects.create(
            user=instance,
            title="Need Help? We're Here for You",
            message="Our customer care team is available 24/7 to assist you. "
            "You can reach us through the in-app chat, email support@betabank.com, "
            "or call our helpline at +1(532)-800-BETA-BANK.",
            notification_type="support",
            priority="medium",
            action_url="/support/",
            action_text="Contact Support",
        )

        # Card creation notification
        Notification.objects.create(
            user=instance,
            title="Your Cards Are Ready!",
            message="We've created your virtual card - it's ready to use immediately for online payments! "
            "Your physical card has been ordered and will arrive at your registered address "
            "within 7-10 business days.",
            notification_type="card",
            priority="medium",
            action_url="/cards/",
            action_text="View Cards",
        )


@receiver(post_save, sender=CustomUser)
def create_notification_templates(sender, instance, created, **kwargs):
    """Create notification templates if they don't exist (only run once)"""
    if created and not NotificationTemplate.objects.exists():
        templates = [
            {
                "template_type": "welcome",
                "title_template": "Welcome to BetaBank, {user_name}!",
                "message_template": "Thank you for joining BetaBank! Your account has been successfully created.",
            },
            {
                "template_type": "security_advice",
                "title_template": "Important Security Tips",
                "message_template": "Keep your account secure: Never share your login details with anyone.",
            },
            {
                "template_type": "customer_care",
                "title_template": "Need Help? We're Here for You",
                "message_template": "Our customer care team is available 24/7 to assist you.",
            },
            {
                "template_type": "card_created",
                "title_template": "Your Card is Ready!",
                "message_template": "Your {card_type} card has been created and is ready to use.",
            },
            {
                "template_type": "transaction_success",
                "title_template": "Transaction Successful",
                "message_template": "Your transaction of {amount} was completed successfully on {date}.",
            },
            {
                "template_type": "login_alert",
                "title_template": "New Login Detected",
                "message_template": "We detected a new login to your account on {date} from {location}.",
            },
        ]

        for template_data in templates:
            NotificationTemplate.objects.create(**template_data)

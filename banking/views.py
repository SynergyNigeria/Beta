from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.db.models import Q, Sum
from django.utils import timezone
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from decimal import Decimal
import json
import os
import uuid
from .models import Wallet, Transaction
from cards.models import Card
from notifications.models import Notification
from accounts.models import CustomUser
from datetime import datetime, timedelta


@login_required
def dashboard(request):
    """Banking dashboard view with user data"""
    user = request.user

    # Get user's wallet
    try:
        wallet = user.wallet
    except:
        # If wallet doesn't exist, this shouldn't happen due to signals, but just in case
        from banking.models import Wallet

        wallet = Wallet.objects.create(user=user, balance=0)

    # Get user's cards
    cards = Card.objects.filter(user=user)

    # Get recent transactions (last 2 for dashboard, but all for history popup)
    recent_transactions = Transaction.objects.filter(user=user).order_by("-created_at")[
        :2
    ]

    # Get all transactions for history popup (last 50)
    all_transactions = Transaction.objects.filter(user=user).order_by("-created_at")[
        :50
    ]

    # Get recent notifications (last 10 for popup, count unread)
    recent_notifications = Notification.objects.filter(user=user).order_by(
        "-created_at"
    )[:10]

    # Count unread notifications
    unread_count = Notification.objects.filter(user=user, is_read=False).count()

    # Calculate some statistics
    today = timezone.now().date()
    thirty_days_ago = today - timedelta(days=30)

    # Total transactions this month
    monthly_transactions = Transaction.objects.filter(
        user=user, created_at__date__gte=thirty_days_ago
    ).count()

    # Total sent this month (withdrawals and transfer_sent)
    monthly_sent = (
        Transaction.objects.filter(
            user=user,
            created_at__date__gte=thirty_days_ago,
            transaction_type__in=["withdrawal", "transfer_sent", "payment"],
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )

    # Total received this month (deposits and transfer_received)
    monthly_received = (
        Transaction.objects.filter(
            user=user,
            created_at__date__gte=thirty_days_ago,
            transaction_type__in=["deposit", "transfer_received", "refund"],
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )

    context = {
        "user": user,
        "wallet": wallet,
        "cards": cards,
        "recent_transactions": recent_transactions,
        "all_transactions": all_transactions,
        "recent_notifications": recent_notifications,
        "unread_count": unread_count,
        "monthly_transactions": monthly_transactions,
        "monthly_sent": monthly_sent,
        "monthly_received": monthly_received,
        "total_cards": cards.count(),
        "account_number_formatted": format_account_number(user.account_number),
        # Dates for template (avoid invalid {% now ... as var %} usage in template)
        "today_date": timezone.now().date(),
        "yesterday_date": timezone.now().date() - timedelta(days=1),
    }

    return render(request, "dashboard.html", context)


def format_account_number(account_number):
    """Format account number like 4532-8976-3421-2847"""
    if len(account_number) >= 12:
        return f"{account_number[:4]}-{account_number[4:8]}-{account_number[8:12]}"
    return account_number


@login_required
def wallet_detail(request):
    """Wallet detail view"""
    return HttpResponse("Wallet detail view - Coming soon!")


@login_required
def transfer(request):
    """Money transfer view with PIN verification"""
    user = request.user

    # Get user's wallet
    try:
        wallet = user.wallet
    except:
        # If wallet doesn't exist, create one
        wallet = Wallet.objects.create(user=user, balance=0)

    if request.method == "GET":
        # Display transfer form
        context = {
            "user": user,
            "wallet": wallet,
            "account_number_formatted": format_account_number(user.account_number),
        }
        return render(request, "transfer.html", context)

    elif request.method == "POST":
        # Handle transfer processing and PIN verification
        if request.content_type == "application/json":
            import json

            data = json.loads(request.body)
            action = data.get("action")

            if action == "verify_pin":
                return handle_pin_verification(request, user, wallet, data)
            elif action == "process_transfer":
                return process_transfer(request, user, wallet, data)

        # Handle regular form submission (for non-AJAX requests)
        recipient = request.POST.get("recipient", "").strip()
        amount = request.POST.get("amount", "0")
        description = request.POST.get("description", "Beta Bank Transfer").strip()
        pin = request.POST.get("pin", "").strip()

        try:
            amount = Decimal(amount)
        except:
            messages.error(request, "Invalid amount specified.")
            return redirect("banking:transfer")

        # Validate transfer
        if not recipient:
            messages.error(request, "Recipient is required.")
            return redirect("banking:transfer")

        if amount <= 0:
            messages.error(request, "Amount must be greater than zero.")
            return redirect("banking:transfer")

        if amount > wallet.balance:
            messages.error(request, "Insufficient funds.")
            return redirect("banking:transfer")

        # Verify PIN
        if not user.verify_customer_pin(pin):
            messages.error(request, "Invalid PIN. Please try again.")
            return redirect("banking:transfer")

        # Process transfer
        success, message, transaction_data = execute_transfer(
            user, wallet, recipient, amount, description
        )

        if success:
            messages.success(
                request,
                f"Transfer successful! Transaction ID: {transaction_data['transaction_id']}",
            )
            return redirect("banking:dashboard")
        else:
            messages.error(request, message)
            return redirect("banking:transfer")


def handle_pin_verification(request, user, wallet, data):
    """Handle PIN verification for transfers"""
    pin = data.get("pin", "").strip()
    amount = data.get("amount", 0)
    recipient = data.get("recipient", "").strip()

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse(
            {"success": False, "error": "Invalid amount", "stay_on_pin": True}
        )

    # Validate PIN
    if not user.verify_customer_pin(pin):
        return JsonResponse(
            {
                "success": False,
                "error": "The Customer ID PIN you entered is incorrect. Please check and try again.",
                "stay_on_pin": True,
            }
        )

    # Validate transfer details
    if not recipient:
        return JsonResponse({"success": False, "error": "Recipient is required"})

    if amount <= 0:
        return JsonResponse(
            {"success": False, "error": "Amount must be greater than zero"}
        )

    if amount > wallet.balance:
        return JsonResponse({"success": False, "error": "Insufficient funds"})

    return JsonResponse({"success": True, "message": "PIN verified successfully"})


def process_transfer(request, user, wallet, data):
    """Process the actual transfer after PIN verification"""
    recipient = data.get("recipient", "").strip()
    amount = data.get("amount", 0)
    description = data.get("description", "Beta Bank Transfer").strip()

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse({"success": False, "error": "Invalid amount"})

    # Execute transfer
    success, message, transaction_data = execute_transfer(
        user, wallet, recipient, amount, description
    )

    if success:
        return JsonResponse(
            {
                "success": True,
                "message": "Transfer completed successfully",
                "transaction_data": transaction_data,
                "show_receipt": True,
            }
        )
    else:
        return JsonResponse({"success": False, "error": message})


def execute_transfer(
    sender_user, sender_wallet, recipient_identifier, amount, description
):
    """Execute the transfer transaction"""
    try:
        with transaction.atomic():
            # Check if recipient exists in our system
            recipient_user = None
            try:
                # Try to find recipient by account number, email, or username
                recipient_user = CustomUser.objects.filter(
                    Q(account_number=recipient_identifier)
                    | Q(email=recipient_identifier)
                    | Q(username=recipient_identifier)
                    | Q(full_name__icontains=recipient_identifier)
                ).first()
            except:
                pass

            # Record balance before transaction
            balance_before = sender_wallet.balance

            # Debit sender account
            if not sender_wallet.can_debit(amount):
                return False, "Insufficient funds or account is frozen", None

            sender_wallet.debit(amount)
            balance_after = sender_wallet.balance

            # Create transaction record for sender
            sender_transaction = Transaction.objects.create(
                user=sender_user,
                wallet=sender_wallet,
                transaction_type="transfer_sent",
                amount=amount,
                description=description,
                recipient_account=recipient_identifier,
                recipient_name=(
                    recipient_user.full_name if recipient_user else recipient_identifier
                ),
                status="completed",
                pin_verified=True,
                balance_before=balance_before,
                balance_after=balance_after,
                completed_at=timezone.now(),
            )

            # If recipient exists in our system, credit their account
            if recipient_user and hasattr(recipient_user, "wallet"):
                recipient_wallet = recipient_user.wallet
                recipient_balance_before = recipient_wallet.balance
                recipient_wallet.credit(amount)
                recipient_balance_after = recipient_wallet.balance

                # Create transaction record for recipient
                Transaction.objects.create(
                    user=recipient_user,
                    wallet=recipient_wallet,
                    transaction_type="transfer_received",
                    amount=amount,
                    description=f"Transfer from {sender_user.full_name or sender_user.username}",
                    recipient_account=sender_user.account_number,
                    recipient_name=sender_user.full_name or sender_user.username,
                    status="completed",
                    pin_verified=True,
                    balance_before=recipient_balance_before,
                    balance_after=recipient_balance_after,
                    completed_at=timezone.now(),
                )

                # Create notification for recipient
                Notification.objects.create(
                    user=recipient_user,
                    title="Money Received",
                    message=f"You received ${amount} from {sender_user.full_name or sender_user.username}",
                    notification_type="transaction",
                    priority="medium",
                )

            # Create notification for sender
            Notification.objects.create(
                user=sender_user,
                title="Transfer Successful",
                message=f"You successfully sent ${amount} to {recipient_identifier}",
                notification_type="transaction",
                priority="medium",
            )

            # Return transaction data for receipt
            transaction_data = {
                "transaction_id": str(sender_transaction.transaction_id),
                "date": sender_transaction.completed_at.strftime("%B %d, %Y"),
                "time": sender_transaction.completed_at.strftime("%I:%M %p"),
                "datetime": sender_transaction.completed_at.isoformat(),
                "from_account": sender_user.full_name or sender_user.username,
                "from_account_number": format_account_number(
                    sender_user.account_number
                ),
                "to_account": (
                    recipient_user.full_name if recipient_user else recipient_identifier
                ),
                "to_account_number": (
                    format_account_number(recipient_user.account_number)
                    if recipient_user
                    else recipient_identifier
                ),
                "amount": float(amount),
                "description": description,
                "status": "Completed",
                "new_balance": float(balance_after),
                "reference_number": sender_transaction.reference_number
                or str(sender_transaction.transaction_id)[:8].upper(),
            }

            return (
                True,
                "Transfer completed successfully",
                transaction_data,
            )

    except Exception as e:
        return False, f"Transfer failed: {str(e)}", None


def handle_withdrawal_pin_verification(request, user, wallet, data):
    """Handle PIN verification for withdrawals"""
    pin = data.get("pin", "").strip()
    amount = data.get("amount", 0)
    account_name = data.get("account_name", "").strip()
    account_number = data.get("account_number", "").strip()

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse({"success": False, "error": "Invalid amount"})

    # Validate PIN
    if not user.verify_customer_pin(pin):
        return JsonResponse(
            {
                "success": False,
                "error": "The Customer ID PIN you entered is incorrect. Please check and try again.",
            }
        )

    # Validate withdrawal details
    if not account_name:
        return JsonResponse(
            {"success": False, "error": "Account holder name is required"}
        )

    if not account_number:
        return JsonResponse({"success": False, "error": "Account number is required"})

    if amount <= 0:
        return JsonResponse(
            {"success": False, "error": "Amount must be greater than zero"}
        )

    if amount > wallet.balance:
        return JsonResponse({"success": False, "error": "Insufficient funds"})

    return JsonResponse({"success": True, "message": "PIN verified successfully"})


def process_withdrawal(request, user, wallet, data):
    """Process the actual withdrawal after PIN verification"""
    account_name = data.get("account_name", "").strip()
    account_number = data.get("account_number", "").strip()
    amount = data.get("amount", 0)
    description = data.get("description", "Beta Bank Withdrawal").strip()

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse({"success": False, "error": "Invalid amount"})

    # Execute withdrawal
    success, message, transaction_id = execute_withdrawal(
        user, wallet, account_name, account_number, amount, description
    )

    if success:
        return JsonResponse(
            {
                "success": True,
                "message": "Withdrawal completed successfully",
                "transaction_id": str(transaction_id),
                "new_balance": float(wallet.balance),
            }
        )
    else:
        return JsonResponse({"success": False, "error": message})


def execute_withdrawal(user, wallet, account_name, account_number, amount, description):
    """Execute the withdrawal transaction"""
    try:
        with transaction.atomic():
            # Record balance before transaction
            balance_before = wallet.balance

            # Debit user account
            if not wallet.can_debit(amount):
                return False, "Insufficient funds or account is frozen", None

            wallet.debit(amount)
            balance_after = wallet.balance

            # Create transaction record
            withdrawal_transaction = Transaction.objects.create(
                user=user,
                wallet=wallet,
                transaction_type="withdrawal",
                amount=amount,
                description=description,
                recipient_account=account_number,
                recipient_name=account_name,
                status="completed",
                pin_verified=True,
                balance_before=balance_before,
                balance_after=balance_after,
                completed_at=timezone.now(),
            )

            # Create notification for user
            Notification.objects.create(
                user=user,
                title="Withdrawal Successful",
                message=f"You successfully withdrew ${amount} to {account_name} ({account_number})",
                notification_type="transaction",
                priority="medium",
            )

            return (
                True,
                "Withdrawal completed successfully",
                withdrawal_transaction.transaction_id,
            )

    except Exception as e:
        return False, f"Withdrawal failed: {str(e)}", None


@login_required
def deposit(request):
    """Money deposit view with USDT and Gift Card options"""
    user = request.user

    # Get user's wallet
    try:
        wallet = user.wallet
    except:
        # If wallet doesn't exist, create one
        wallet = Wallet.objects.create(user=user, balance=0)

    if request.method == "GET":
        # Display deposit form
        context = {
            "user": user,
            "wallet": wallet,
            "account_number_formatted": format_account_number(user.account_number),
            "usdt_wallet_address": "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE",  # Platform USDT wallet address
        }
        return render(request, "deposit.html", context)

    elif request.method == "POST":
        # Handle deposit processing
        if request.content_type == "application/json":
            import json

            data = json.loads(request.body)
            action = data.get("action")

            if action == "submit_usdt_deposit":
                return handle_usdt_deposit(request, user, wallet, data)
            elif action == "submit_gift_card_deposit":
                return handle_gift_card_deposit(request, user, wallet, data)

        # Handle regular form submission (for non-AJAX requests)
        deposit_method = request.POST.get("deposit_method", "").strip()
        amount = request.POST.get("amount", "0")

        try:
            amount = Decimal(amount)
        except:
            messages.error(request, "Invalid amount specified.")
            return redirect("banking:deposit")

        if amount <= 0:
            messages.error(request, "Amount must be greater than zero.")
            return redirect("banking:deposit")

        if deposit_method == "usdt":
            # Handle USDT deposit
            transaction_proof = request.FILES.get("transaction_proof")
            if not transaction_proof:
                messages.error(request, "Transaction proof screenshot is required.")
                return redirect("banking:deposit")

            success, message, transaction_id = execute_usdt_deposit(
                user, wallet, amount, transaction_proof
            )
        elif deposit_method == "gift_card":
            # Handle Gift Card deposit
            card_type = request.POST.get("card_type", "").strip()
            card_code = request.POST.get("card_code", "").strip()
            card_image = request.FILES.get("card_image")

            if not card_type:
                messages.error(request, "Gift card type is required.")
                return redirect("banking:deposit")

            if not card_code and not card_image:
                messages.error(request, "Either gift card code or image is required.")
                return redirect("banking:deposit")

            success, message, transaction_id = execute_gift_card_deposit(
                user, wallet, amount, card_type, card_code, card_image
            )
        else:
            messages.error(request, "Invalid deposit method.")
            return redirect("banking:deposit")

        if success:
            messages.success(
                request, f"Deposit request submitted! Request ID: {transaction_id}"
            )
            return redirect("banking:dashboard")
        else:
            messages.error(request, message)
            return redirect("banking:deposit")


def handle_usdt_deposit(request, user, wallet, data):
    """Handle USDT deposit request via AJAX"""
    amount = data.get("amount", 0)

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse({"success": False, "error": "Invalid amount"})

    if amount < 10:
        return JsonResponse(
            {"success": False, "error": "Minimum deposit amount is $10 USDT"}
        )

    # Note: In a real implementation, you would verify the USDT transaction on the blockchain
    # For now, we'll create a pending deposit that requires admin approval

    success, message, transaction_id = create_pending_deposit(
        user, wallet, amount, "usdt", "USDT Cryptocurrency Deposit"
    )

    if success:
        return JsonResponse(
            {
                "success": True,
                "message": "USDT deposit request submitted successfully",
                "transaction_id": str(transaction_id),
            }
        )
    else:
        return JsonResponse({"success": False, "error": message})


def handle_gift_card_deposit(request, user, wallet, data):
    """Handle Gift Card deposit request via AJAX"""
    amount = data.get("amount", 0)
    card_type = data.get("card_type", "").strip()
    card_code = data.get("card_code", "").strip()

    try:
        amount = Decimal(str(amount))
    except:
        return JsonResponse({"success": False, "error": "Invalid amount"})

    if amount < 10:
        return JsonResponse(
            {"success": False, "error": "Minimum deposit amount is $10"}
        )

    if not card_type:
        return JsonResponse({"success": False, "error": "Gift card type is required"})

    if not card_code:
        return JsonResponse(
            {"success": False, "error": "Gift card code or image is required"}
        )

    success, message, transaction_id = create_pending_deposit(
        user,
        wallet,
        amount,
        "gift_card",
        f"{card_type.title()} Gift Card Deposit",
        extra_data={"card_type": card_type, "card_code": card_code},
    )

    if success:
        return JsonResponse(
            {
                "success": True,
                "message": "Gift card deposit request submitted successfully",
                "transaction_id": str(transaction_id),
            }
        )
    else:
        return JsonResponse({"success": False, "error": message})


def execute_usdt_deposit(user, wallet, amount, transaction_proof):
    """Execute USDT deposit with file upload"""
    try:
        # Save the uploaded file
        import os
        from django.core.files.storage import default_storage
        from django.conf import settings

        # Create unique filename
        file_extension = os.path.splitext(transaction_proof.name)[1]
        file_name = f"usdt_deposits/{user.id}_{timezone.now().strftime('%Y%m%d_%H%M%S')}{file_extension}"

        # Save file
        file_path = default_storage.save(file_name, transaction_proof)

        # Create pending deposit transaction
        success, message, transaction_id = create_pending_deposit(
            user,
            wallet,
            amount,
            "usdt",
            "USDT Cryptocurrency Deposit",
            extra_data={"proof_file": file_path},
        )

        return success, message, transaction_id

    except Exception as e:
        return False, f"File upload failed: {str(e)}", None


def execute_gift_card_deposit(user, wallet, amount, card_type, card_code, card_image):
    """Execute Gift Card deposit with optional file upload"""
    try:
        extra_data = {"card_type": card_type}

        if card_code:
            extra_data["card_code"] = card_code

        if card_image:
            # Save the uploaded file
            import os
            from django.core.files.storage import default_storage

            # Create unique filename
            file_extension = os.path.splitext(card_image.name)[1]
            file_name = f"gift_card_deposits/{user.id}_{timezone.now().strftime('%Y%m%d_%H%M%S')}{file_extension}"

            # Save file
            file_path = default_storage.save(file_name, card_image)
            extra_data["card_image"] = file_path

        # Create pending deposit transaction
        success, message, transaction_id = create_pending_deposit(
            user,
            wallet,
            amount,
            "gift_card",
            f"{card_type.title()} Gift Card Deposit",
            extra_data=extra_data,
        )

        return success, message, transaction_id

    except Exception as e:
        return False, f"Deposit processing failed: {str(e)}", None


def create_pending_deposit(
    user, wallet, amount, deposit_method, description, extra_data=None
):
    """Create a pending deposit transaction that requires admin approval"""
    try:
        with transaction.atomic():
            # Create transaction record with pending status
            deposit_transaction = Transaction.objects.create(
                user=user,
                wallet=wallet,
                transaction_type="deposit",
                amount=amount,
                description=description,
                status="pending",  # Pending admin approval
                pin_verified=False,  # No PIN required for deposits
                balance_before=wallet.balance,
                balance_after=wallet.balance,  # Balance doesn't change until approved
                # Store additional data in description or create custom fields
                recipient_account=deposit_method,  # Store deposit method
                recipient_name=(
                    str(extra_data) if extra_data else ""
                ),  # Store extra data as string
            )

            # Create notification for user
            Notification.objects.create(
                user=user,
                title="Deposit Request Submitted",
                message=f"Your {description} of ${amount} has been submitted and is pending approval.",
                notification_type="transaction",
                priority="medium",
            )

            # TODO: Create notification for admin users about pending deposit
            # You might want to create a separate notification system for admins

            return (
                True,
                "Deposit request submitted successfully",
                deposit_transaction.transaction_id,
            )

    except Exception as e:
        return False, f"Deposit submission failed: {str(e)}", None


@login_required
def withdraw(request):
    """Money withdrawal view with PIN verification"""
    user = request.user

    # Get user's wallet
    try:
        wallet = user.wallet
    except:
        # If wallet doesn't exist, create one
        wallet = Wallet.objects.create(user=user, balance=0)

    if request.method == "GET":
        # Display withdrawal form
        context = {
            "user": user,
            "wallet": wallet,
            "account_number_formatted": format_account_number(user.account_number),
        }
        return render(request, "withdraw.html", context)

    elif request.method == "POST":
        # Handle withdrawal processing and PIN verification
        if request.content_type == "application/json":
            import json

            data = json.loads(request.body)
            action = data.get("action")

            if action == "verify_pin":
                return handle_withdrawal_pin_verification(request, user, wallet, data)
            elif action == "process_withdrawal":
                return process_withdrawal(request, user, wallet, data)

        # Handle regular form submission (for non-AJAX requests)
        account_name = request.POST.get("account_name", "").strip()
        account_number = request.POST.get("account_number", "").strip()
        amount = request.POST.get("amount", "0")
        description = request.POST.get("description", "Beta Bank Withdrawal").strip()
        pin = request.POST.get("pin", "").strip()

        try:
            amount = Decimal(amount)
        except:
            messages.error(request, "Invalid amount specified.")
            return redirect("banking:withdraw")

        # Validate withdrawal
        if not account_name:
            messages.error(request, "Account holder name is required.")
            return redirect("banking:withdraw")

        if not account_number:
            messages.error(request, "Account number is required.")
            return redirect("banking:withdraw")

        if amount <= 0:
            messages.error(request, "Amount must be greater than zero.")
            return redirect("banking:withdraw")

        if amount > wallet.balance:
            messages.error(request, "Insufficient funds.")
            return redirect("banking:withdraw")

        # Verify PIN
        if not user.verify_customer_pin(pin):
            messages.error(request, "Invalid PIN. Please try again.")
            return redirect("banking:withdraw")

        # Process withdrawal
        success, message, transaction_id = execute_withdrawal(
            user, wallet, account_name, account_number, amount, description
        )

        if success:
            messages.success(
                request, f"Withdrawal successful! Transaction ID: {transaction_id}"
            )
            return redirect("banking:dashboard")
        else:
            messages.error(request, message)
            return redirect("banking:withdraw")


@login_required
def transaction_history(request):
    """Transaction history view"""
    return HttpResponse("Transaction history view - Coming soon!")


@login_required
def transaction_detail(request, transaction_id):
    """Transaction detail view"""
    return HttpResponse(f"Transaction detail view for {transaction_id} - Coming soon!")


@login_required
def service_payments(request):
    """Service payments view"""
    return render(request, "service-payment.html")


@login_required
def cards(request):
    """Cards management view"""
    user = request.user

    # Get user's wallet
    try:
        wallet = user.wallet
    except:
        # If wallet doesn't exist, create one
        wallet = Wallet.objects.create(user=user, balance=0)

    # Get user's cards (if you have a Card model)
    user_cards = []
    try:
        from cards.models import Card

        user_cards = Card.objects.filter(user=user).order_by("-created_at")

        # If user has no cards, create a default virtual card
        if not user_cards.exists():
            default_card = Card.objects.create(
                user=user,
                wallet=wallet,
                card_type="virtual",
                card_name="Main Virtual Card",
                cardholder_name=(
                    user.full_name.upper() if user.full_name else user.username.upper()
                ),
            )
            user_cards = Card.objects.filter(user=user).order_by("-created_at")

    except Exception as e:
        # If cards app is not available, we'll use empty list
        print(f"Cards error: {e}")
        pass

    context = {
        "user": user,
        "wallet": wallet,
        "cards": user_cards,
        "account_number_formatted": format_account_number(user.account_number),
    }
    return render(request, "cards.html", context)


@login_required
def mark_notification_read(request, notification_id):
    """Mark a specific notification as read"""
    if request.method == "POST":
        try:
            notification = get_object_or_404(
                Notification, notification_id=notification_id, user=request.user
            )
            notification.mark_as_read()
            return JsonResponse({"success": True})
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)})
    return JsonResponse({"success": False, "error": "Invalid request method"})


@login_required
def mark_all_notifications_read(request):
    """Mark all notifications as read for the current user"""
    if request.method == "POST":
        try:
            unread_notifications = Notification.objects.filter(
                user=request.user, is_read=False
            )
            count = unread_notifications.count()
            for notification in unread_notifications:
                notification.mark_as_read()
            return JsonResponse({"success": True, "marked_count": count})
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)})
    return JsonResponse({"success": False, "error": "Invalid request method"})


@login_required
def get_unread_count(request):
    """Get current unread notification count"""
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({"unread_count": unread_count})


@login_required
def search_recipients(request):
    """Search for potential transfer recipients"""
    if request.method == "GET":
        query = request.GET.get("q", "").strip()

        if len(query) < 2:  # Minimum 2 characters to search
            return JsonResponse({"recipients": []})

        # Search users by various fields, excluding the current user
        recipients = CustomUser.objects.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(phone_number__icontains=query)
            | Q(account_number__icontains=query)
        ).exclude(id=request.user.id)[
            :5
        ]  # Limit to 5 results

        # Format results
        recipient_list = []
        for user in recipients:
            # Determine the match type for display
            match_type = ""
            if query.lower() in user.username.lower():
                match_type = "username"
                match_value = user.username
            elif query.lower() in user.email.lower():
                match_type = "email"
                match_value = user.email
            elif user.phone_number and query in user.phone_number:
                match_type = "phone"
                match_value = user.phone_number
            elif query in user.account_number:
                match_type = "account"
                match_value = format_account_number(user.account_number)
            else:
                match_type = "name"
                match_value = user.full_name

            recipient_list.append(
                {
                    "id": user.id,
                    "name": user.full_name,
                    "username": user.username,
                    "email": user.email,
                    "phone": user.phone_number,
                    "account_number": format_account_number(user.account_number),
                    "match_type": match_type,
                    "match_value": match_value,
                    "display_name": f"{user.full_name} (@{user.username})",
                }
            )

        return JsonResponse({"recipients": recipient_list})

    return JsonResponse({"error": "Invalid request method"}, status=405)


@login_required
def verify_recipient(request):
    """Get recipient suggestions based on search query"""
    if request.method == "GET":
        query = request.GET.get("q", "").strip()

        if len(query) < 2:  # Minimum 2 characters for suggestions
            return JsonResponse(
                {
                    "found": False,
                    "suggestions": [],
                    "message": "Enter at least 2 characters",
                }
            )

        # Search for multiple potential matches
        exact_matches = CustomUser.objects.filter(
            Q(username__iexact=query)
            | Q(email__iexact=query)
            | Q(phone_number__iexact=query)
            | Q(account_number__iexact=query)
        ).exclude(id=request.user.id)

        partial_matches = (
            CustomUser.objects.filter(
                Q(full_name__icontains=query)
                | Q(username__icontains=query)
                | Q(email__icontains=query)
            )
            .exclude(id=request.user.id)
            .exclude(id__in=exact_matches)
        )

        # Combine results with exact matches first
        all_matches = list(exact_matches) + list(partial_matches)

        # Limit to 5 suggestions
        suggestions = []
        for recipient in all_matches[:5]:
            # Determine match type
            match_type = "partial"
            match_field = ""

            if recipient.username.lower() == query.lower():
                match_type = "exact"
                match_field = "username"
            elif recipient.email.lower() == query.lower():
                match_type = "exact"
                match_field = "email"
            elif recipient.phone_number == query:
                match_type = "exact"
                match_field = "phone"
            elif recipient.account_number == query:
                match_type = "exact"
                match_field = "account"
            elif query.lower() in recipient.full_name.lower():
                match_field = "name"
            elif query.lower() in recipient.username.lower():
                match_field = "username"
            elif query.lower() in recipient.email.lower():
                match_field = "email"

            suggestions.append(
                {
                    "id": recipient.id,
                    "name": recipient.full_name,
                    "username": recipient.username,
                    "email": recipient.email,
                    "phone": recipient.phone_number,
                    "account_number": format_account_number(recipient.account_number),
                    "match_type": match_type,
                    "match_field": match_field,
                    "display_name": f"{recipient.full_name} (@{recipient.username})",
                    "display_subtitle": f"Account: {format_account_number(recipient.account_number)}",
                    "masked_email": (
                        f"{recipient.email[:3]}***@{recipient.email.split('@')[1]}"
                        if recipient.email and len(recipient.email) > 6
                        else recipient.email
                    ),
                    "masked_phone": (
                        f"{recipient.phone_number[:3]}***{recipient.phone_number[-2:]}"
                        if recipient.phone_number and len(recipient.phone_number) > 5
                        else recipient.phone_number
                    ),
                }
            )

        return JsonResponse(
            {
                "found": len(suggestions) > 0,
                "suggestions": suggestions,
                "total": len(suggestions),
            }
        )

    return JsonResponse(
        {"found": False, "suggestions": [], "message": "Invalid request"}
    )


@login_required
def transaction_receipt(request, transaction_id):
    """Display transaction receipt"""
    transaction_obj = get_object_or_404(
        Transaction, transaction_id=transaction_id, user=request.user
    )

    context = {
        "transaction": transaction_obj,
        "user": request.user,
    }
    return render(request, "receipt.html", context)


@login_required
def transaction_receipt_pdf(request, transaction_id):
    """Generate PDF receipt for transaction"""
    from django.template.loader import get_template
    from django.http import HttpResponse
    from io import BytesIO

    try:
        # Try to import reportlab for PDF generation
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib.colors import HexColor
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
            Table,
            TableStyle,
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

        transaction_obj = get_object_or_404(
            Transaction, transaction_id=transaction_id, user=request.user
        )

        # Create PDF response
        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="beta_bank_receipt_{transaction_id}.pdf"'
        )

        # Create PDF document
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5 * inch)

        # Get styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            textColor=HexColor("#1E40AF"),
            alignment=TA_CENTER,
            spaceAfter=20,
        )

        subtitle_style = ParagraphStyle(
            "CustomSubtitle",
            parent=styles["Normal"],
            fontSize=14,
            textColor=HexColor("#6B7280"),
            alignment=TA_CENTER,
            spaceAfter=30,
        )

        # Build PDF content
        content = []

        # Header
        content.append(Paragraph("BETA BANK", title_style))
        content.append(Paragraph("Transaction Receipt", subtitle_style))

        # Transaction details table
        data = [
            ["Transaction ID:", str(transaction_obj.transaction_id)],
            [
                "Date & Time:",
                transaction_obj.created_at.strftime("%B %d, %Y at %I:%M %p"),
            ],
            ["Type:", transaction_obj.get_transaction_type_display()],
            [
                "From:",
                f"{request.user.full_name} ({format_account_number(request.user.account_number)})",
            ],
            [
                "To:",
                f"{transaction_obj.recipient_name} ({transaction_obj.recipient_account})",
            ],
            ["Amount:", f"${transaction_obj.amount:,.2f}"],
            ["Description:", transaction_obj.description],
            ["Status:", transaction_obj.get_status_display()],
            ["Balance After:", f"${transaction_obj.balance_after:,.2f}"],
        ]

        table = Table(data, colWidths=[2 * inch, 4 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 12),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 1, HexColor("#E5E7EB")),
                    ("BACKGROUND", (0, 0), (0, -1), HexColor("#F9FAFB")),
                ]
            )
        )

        content.append(table)
        content.append(Spacer(1, 30))

        # Footer
        footer_style = ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            fontSize=10,
            textColor=HexColor("#6B7280"),
            alignment=TA_CENTER,
        )

        content.append(Paragraph("Thank you for using Beta Bank!", footer_style))
        content.append(
            Paragraph("For support, contact us at support@betabank.com", footer_style)
        )

        # Build PDF
        doc.build(content)

        # Get PDF data
        pdf = buffer.getvalue()
        buffer.close()
        response.write(pdf)

        return response

    except ImportError:
        # If reportlab is not installed, return a simple text response
        transaction_obj = get_object_or_404(
            Transaction, transaction_id=transaction_id, user=request.user
        )

        response = HttpResponse(content_type="text/plain")
        response["Content-Disposition"] = (
            f'attachment; filename="beta_bank_receipt_{transaction_id}.txt"'
        )

        receipt_text = f"""
BETA BANK - TRANSACTION RECEIPT
{'='*50}

Transaction ID: {transaction_obj.transaction_id}
Date & Time: {transaction_obj.created_at.strftime('%B %d, %Y at %I:%M %p')}
Type: {transaction_obj.get_transaction_type_display()}
From: {request.user.full_name} ({format_account_number(request.user.account_number)})
To: {transaction_obj.recipient_name} ({transaction_obj.recipient_account})
Amount: ${transaction_obj.amount:,.2f}
Description: {transaction_obj.description}
Status: {transaction_obj.get_status_display()}
Balance After: ${transaction_obj.balance_after:,.2f}

{'='*50}
Thank you for using Beta Bank!
For support, contact us at support@betabank.com
        """

        response.write(receipt_text)
        return response

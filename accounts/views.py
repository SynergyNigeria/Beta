from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q, Sum
from django.core.paginator import Paginator
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.urls import reverse
from .models import CustomUser, ManagerProfile
from banking.models import Wallet, Transaction
from cards.models import Card
from notifications.models import Notification
import json
from datetime import datetime


def is_manager(user):
    """Check if user is a manager"""
    return user.is_authenticated and user.is_manager


# Regular user views
def register(request):
    """User registration view with comprehensive error handling"""
    if request.method == "POST":
        try:
            # Get form data
            username = request.POST.get("username", "").strip()
            email = request.POST.get("email", "").strip()
            password = request.POST.get("password", "")
            confirm_password = request.POST.get("confirm_password", "")
            full_name = request.POST.get("full_name", "").strip()
            phone_number = request.POST.get("phone_number", "").strip()
            date_of_birth = request.POST.get("date_of_birth", "")
            address = request.POST.get("address", "").strip()
            id_type = request.POST.get("id_type", "")
            id_number = request.POST.get("id_number", "").strip()

            # Validation errors list
            errors = []

            # Basic field validation
            if not username:
                errors.append("Username is required.")
            elif len(username) < 3:
                errors.append("Username must be at least 3 characters long.")
            elif CustomUser.objects.filter(username=username).exists():
                errors.append("Username already exists.")

            if not email:
                errors.append("Email is required.")
            elif CustomUser.objects.filter(email=email).exists():
                errors.append("Email address already registered.")

            if not password:
                errors.append("Password is required.")
            elif len(password) < 8:
                errors.append("Password must be at least 8 characters long.")

            if password != confirm_password:
                errors.append("Passwords do not match.")

            if not full_name:
                errors.append("Full name is required.")

            if not phone_number:
                errors.append("Phone number is required.")
            elif CustomUser.objects.filter(phone_number=phone_number).exists():
                errors.append("Phone number already registered.")

            if not date_of_birth:
                errors.append("Date of birth is required.")
            else:
                try:
                    birth_date = datetime.strptime(date_of_birth, "%Y-%m-%d")
                    today = datetime.now()
                    age = (
                        today.year
                        - birth_date.year
                        - (
                            (today.month, today.day)
                            < (birth_date.month, birth_date.day)
                        )
                    )
                    if age < 13:
                        errors.append("You must be at least 13 years old to register.")
                except ValueError:
                    errors.append("Invalid date of birth format.")

            if not address:
                errors.append("Address is required.")

            if not id_type:
                errors.append("ID type is required.")

            if not id_number:
                errors.append("ID number is required.")

            # If there are errors, return form with errors
            if errors:
                return render(
                    request,
                    "register.html",
                    {"errors": errors, "form_data": request.POST},
                )

            # Create user
            user = CustomUser.objects.create_user(
                username=username,
                email=email,
                password=password,
                full_name=full_name,
                phone_number=phone_number,
                date_of_birth=date_of_birth,
                address=address,
                id_type=id_type,
                id_number=id_number,
            )

            messages.success(
                request, "Account created successfully! You can now login."
            )
            return redirect(reverse("accounts:login"))

        except IntegrityError as e:
            error_message = "Registration failed due to duplicate information."
            if "username" in str(e):
                error_message = "Username already exists."
            elif "email" in str(e):
                error_message = "Email address already registered."
            elif "phone_number" in str(e):
                error_message = "Phone number already registered."

            return render(
                request,
                "register.html",
                {"errors": [error_message], "form_data": request.POST},
            )
        except Exception as e:
            return render(
                request,
                "register.html",
                {
                    "errors": [f"Registration failed: {str(e)}"],
                    "form_data": request.POST,
                },
            )

    return render(request, "register.html")


def login_view(request):
    """Regular user login view - managers cannot login here"""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not username or not password:
            error = "Both username and password are required."
            return render(request, "login.html", {"error": error, "username": username})

        user = authenticate(request, username=username, password=password)

        if user is not None:
            # Block managers from logging in through regular login
            if user.is_manager:
                error = "Manager accounts cannot login through this portal."
                messages.error(request, error)
                return render(
                    request,
                    "login.html",
                    {
                        "error": error,
                        "username": username,
                    },
                )

            # Check if user account is active
            if not user.is_active_account:
                error = "Your account has been suspended. Please contact support."
                return render(
                    request,
                    "login.html",
                    {"error": error, "username": username},
                )

            login(request, user)
            messages.success(request, f"Welcome back, {user.full_name}!")
            return redirect("banking:dashboard")
        else:
            error = "Invalid username or password."
            messages.error(request, error)
            return render(request, "login.html", {"error": error, "username": username})

    return render(request, "login.html")


def manager_login_view(request):
    """Separate manager login view - only accessible via direct URL"""
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            # Only allow managers to login here
            if user.is_manager:
                login(request, user)
                return redirect("accounts:manager_dashboard")
            else:
                messages.error(request, "This portal is only for manager accounts.")
                return render(
                    request,
                    "accounts/manager_login.html",
                    {
                        "error": "This portal is only for manager accounts.",
                        "username": username,
                    },
                )
        else:
            messages.error(request, "Invalid manager credentials.")
            return render(
                request,
                "accounts/manager_login.html",
                {"error": "Invalid manager credentials.", "username": username},
            )

    return render(request, "accounts/manager_login.html")


def logout_view(request):
    """User logout view"""
    logout(request)
    return redirect("landing")


@login_required
def profile(request):
    """User profile view"""
    return render(request, "accounts/profile.html")


@login_required
def edit_profile(request):
    """Edit user profile"""
    return render(request, "accounts/edit_profile.html")


@login_required
def change_password(request):
    """Change user password"""
    return render(request, "accounts/change_password.html")


@login_required
def security_settings(request):
    """Security settings view"""
    return render(request, "accounts/security.html")


# Manager-specific views
@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_dashboard(request):
    """Manager dashboard with overview statistics"""
    # Additional security check
    if not request.user.is_manager:
        logout(request)
        messages.error(request, "Unauthorized access attempt detected.")
        return redirect("accounts:manager_login")

    # Get all regular users (non-managers)
    users = CustomUser.objects.filter(is_manager=False).order_by("full_name")

    # Prepare user data with additional information
    user_data = []
    for user in users:
        try:
            wallet_balance = user.wallet.balance if hasattr(user, "wallet") else 0
        except:
            wallet_balance = 0

        user_data.append(
            {
                "user": user,
                "wallet_balance": wallet_balance,
                "card_count": Card.objects.filter(user=user).count(),
                "notification_count": Notification.objects.filter(user=user).count(),
            }
        )

    # Calculate statistics
    total_users = len(user_data)
    total_wallets = Wallet.objects.count()
    total_cards = Card.objects.count()
    total_balance = Wallet.objects.aggregate(total=Sum("balance"))["total"] or 0

    context = {
        "users": user_data,
        "total_users": total_users,
        "total_wallets": total_wallets,
        "total_cards": total_cards,
        "total_balance": total_balance,
        "current_time": timezone.now(),
    }
    return render(request, "accounts/manager_dashboard.html", context)


@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_users_list(request):
    """Manager view to see all users with their details"""
    """Manager view to see all users with their details"""
    search_query = request.GET.get("search", "")

    # Get all users (exclude managers)
    users = (
        CustomUser.objects.filter(is_manager=False)
        .select_related("wallet")
        .order_by("-created_at")
    )

    if search_query:
        users = users.filter(
            Q(full_name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(account_number__icontains=search_query)
            | Q(customer_id_pin__icontains=search_query)
        )

    # Pagination
    paginator = Paginator(users, 25)  # Show 25 users per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Prepare user data with wallet balances
    users_data = []
    for user in page_obj:
        wallet_balance = user.get_wallet_balance()
        users_data.append(
            {
                "user": user,
                "wallet_balance": wallet_balance,
                "total_transactions": user.transactions.count(),
                "last_login": user.last_login,
            }
        )

    context = {
        "users_data": users_data,
        "page_obj": page_obj,
        "search_query": search_query,
    }
    return render(request, "accounts/manager_users_list.html", context)


@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_user_detail(request, user_id):
    """Detailed view of a specific user for managers"""
    """Detailed view of a specific user for managers"""
    user = get_object_or_404(CustomUser, id=user_id, is_manager=False)
    wallet = user.wallet
    recent_transactions = user.transactions.order_by("-created_at")[:10]
    cards = Card.objects.filter(user=user)
    notifications = Notification.objects.filter(user=user).order_by("-created_at")[:5]

    context = {
        "target_user": user,
        "wallet": wallet,
        "recent_transactions": recent_transactions,
        "cards": cards,
        "notifications": notifications,
    }
    return render(request, "accounts/manager_user_detail.html", context)


@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_freeze_account(request, user_id):
    """Manager can freeze/unfreeze user accounts"""
    """Manager can freeze/unfreeze user accounts"""
    if request.method == "POST":
        user = get_object_or_404(CustomUser, id=user_id, is_manager=False)
        wallet = user.wallet
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")

        if action == "freeze":
            wallet.is_frozen = True
            wallet.freeze_reason = reason
            user.is_active_account = False
            messages.success(request, f"Account {user.account_number} has been frozen.")
        elif action == "unfreeze":
            wallet.is_frozen = False
            wallet.freeze_reason = ""
            user.is_active_account = True
            messages.success(
                request, f"Account {user.account_number} has been unfrozen."
            )

        wallet.save()
        user.save()

        # Create notification to user
        Notification.objects.create(
            user=user,
            title=f"Account {action.title()}d",
            message=f"Your account has been {action}d by our support team. {reason}",
            notification_type="security",
            priority="high",
        )

    return redirect("accounts:manager_user_detail", user_id=user_id)


@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_reset_pin(request, user_id):
    """Manager can reset user's CustomerID PIN"""
    """Manager can reset user's CustomerID PIN"""
    if request.method == "POST":
        user = get_object_or_404(CustomUser, id=user_id, is_manager=False)

        # Generate new PIN
        import random

        while True:
            new_pin = "".join([str(random.randint(0, 9)) for _ in range(6)])
            if not CustomUser.objects.filter(customer_id_pin=new_pin).exists():
                user.customer_id_pin = new_pin
                user.save()
                break

        # Create notification
        Notification.objects.create(
            user=user,
            title="CustomerID PIN Reset",
            message=f"Your CustomerID PIN has been reset by our support team. Your new PIN is: {new_pin}. Please change it after your next login.",
            notification_type="security",
            priority="urgent",
        )

        messages.success(request, f"PIN reset for {user.full_name}. New PIN: {new_pin}")

    return redirect("accounts:manager_user_detail", user_id=user_id)


@login_required
@user_passes_test(is_manager, login_url="/accounts/mgr-access-portal/")
def manager_export_users(request):
    """Export users data as JSON for manager"""
    """Export users data as JSON for manager"""
    users = CustomUser.objects.filter(is_manager=False).select_related("wallet")

    users_data = []
    for user in users:
        users_data.append(
            {
                "full_name": user.full_name,
                "email": user.email,
                "account_number": user.account_number,
                "customer_id_pin": user.customer_id_pin,
                "wallet_balance": str(user.get_wallet_balance()),
                "is_verified": user.is_verified,
                "is_active": user.is_active_account,
                "phone_number": user.phone_number,
                "created_at": user.created_at.isoformat(),
                "last_login": user.last_login.isoformat() if user.last_login else None,
            }
        )

    return JsonResponse(
        {
            "users": users_data,
            "total_count": len(users_data),
            "exported_at": timezone.now().isoformat(),
        }
    )

def settings_page(request):
    return render(request, "settings.html")
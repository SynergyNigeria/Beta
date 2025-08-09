from django.urls import path
from . import views

app_name = "banking"

urlpatterns = [
    # Dashboard
    path("dashboard/", views.dashboard, name="dashboard"),
    # Wallet URLs
    path("wallet/", views.wallet_detail, name="wallet"),
    # Transaction URLs
    path("transfer/", views.transfer, name="transfer"),
    path("deposit/", views.deposit, name="deposit"),
    path("withdraw/", views.withdraw, name="withdraw"),
    path("transactions/", views.transaction_history, name="transactions"),
    path(
        "transaction/<uuid:transaction_id>/",
        views.transaction_detail,
        name="transaction_detail",
    ),
    # Receipt URLs
    path(
        "receipt/<uuid:transaction_id>/",
        views.transaction_receipt,
        name="transaction_receipt",
    ),
    path(
        "receipt/<uuid:transaction_id>/pdf/",
        views.transaction_receipt_pdf,
        name="transaction_receipt_pdf",
    ),
    # Service payments
    path("pay/", views.service_payments, name="service_payments"),
    # Notification URLs
    path(
        "notifications/mark-read/<uuid:notification_id>/",
        views.mark_notification_read,
        name="mark_notification_read",
    ),
    path(
        "notifications/mark-all-read/",
        views.mark_all_notifications_read,
        name="mark_all_notifications_read",
    ),
    path(
        "notifications/unread-count/", views.get_unread_count, name="get_unread_count"
    ),
    # Transfer URLs
    path("search-recipients/", views.search_recipients, name="search_recipients"),
    path("verify-recipient/", views.verify_recipient, name="verify_recipient"),
    path("service-payment/", views.service_payments, name="service_payment"),
    path("cards/", views.cards, name="cards"),
]

from django.urls import path
from . import views

app_name = "cards"

urlpatterns = [
    # Card management
    path("", views.card_list, name="card_list"),
    path("create/", views.create_card, name="create_card"),
    path("<uuid:card_id>/", views.card_detail, name="card_detail"),
    path("<uuid:card_id>/block/", views.block_card, name="block_card"),
    path("<uuid:card_id>/unblock/", views.unblock_card, name="unblock_card"),
    path("<uuid:card_id>/settings/", views.card_settings, name="card_settings"),
    # Card transactions
    path(
        "<uuid:card_id>/transactions/",
        views.card_transactions,
        name="card_transactions",
    ),
]

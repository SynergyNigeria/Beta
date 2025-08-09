from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse


@login_required
def card_list(request):
    """List all user cards"""
    return HttpResponse("Card list view - Coming soon!")


@login_required
def create_card(request):
    """Create new card view"""
    return HttpResponse("Create card view - Coming soon!")


@login_required
def card_detail(request, card_id):
    """Card detail view"""
    return HttpResponse(f"Card detail view for {card_id} - Coming soon!")


@login_required
def block_card(request, card_id):
    """Block card view"""
    return HttpResponse(f"Block card view for {card_id} - Coming soon!")


@login_required
def unblock_card(request, card_id):
    """Unblock card view"""
    return HttpResponse(f"Unblock card view for {card_id} - Coming soon!")


@login_required
def card_settings(request, card_id):
    """Card settings view"""
    return HttpResponse(f"Card settings view for {card_id} - Coming soon!")


@login_required
def card_transactions(request, card_id):
    """Card transactions view"""
    return HttpResponse(f"Card transactions view for {card_id} - Coming soon!")

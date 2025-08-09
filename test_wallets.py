#!/usr/bin/env python
import os
import django

# Set up Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "betabank.settings")
django.setup()

from accounts.models import CustomUser
from banking.models import Wallet

# Test the hasattr approach
print("Testing wallet access for all users:")
print("=" * 50)

for user in CustomUser.objects.all():
    print(f"User: {user.username}")
    print(f'  - hasattr(user, "wallet"): {hasattr(user, "wallet")}')

    try:
        wallet = user.wallet
        print(f"  - wallet exists: Yes")
        print(f"  - wallet.balance: ${wallet.balance}")
        print(f"  - wallet.is_active: {wallet.is_active}")
    except Wallet.DoesNotExist:
        print(f"  - wallet exists: No")
    except Exception as e:
        print(f"  - error accessing wallet: {e}")
    print("-" * 30)

print(f"\nSummary:")
print(f"Total users: {CustomUser.objects.count()}")
print(f"Total wallets: {Wallet.objects.count()}")

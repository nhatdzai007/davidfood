import os
import sys
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.test import Client
from django.urls import reverse
from apps.accounts.models import User
from apps.catalog.models import Dish, Restaurant
from apps.chefs.models import Chef
from apps.core.management_registry import REGISTRY


def check(client, name, args=None, expected=200):
    path = reverse(name, args=args)
    try:
        response = client.get(path)
        result = {'path': path, 'expected': expected, 'actual': response.status_code, 'pass': response.status_code == expected}
    except Exception as error:
        result = {'path': path, 'pass': False, 'error': str(error)}
    results.append(result)


results = []
client = Client()
for name in ['home', 'dishes', 'restaurants', 'chefs', 'promotions', 'recommendations', 'about', 'login', 'register', 'password_reset']:
    check(client, name)
check(client, 'dish_detail', [Dish.objects.first().slug])
check(client, 'restaurant_detail', [Restaurant.objects.first().slug])
check(client, 'chef_detail', [Chef.objects.first().slug])
for role in ['customer', 'restaurant', 'chef', 'shipper', 'admin']:
    user = User.objects.get(email=f'{role}@davidfood.local')
    client.force_login(user, backend='apps.accounts.backends.EmailBackend')
    for route in ['account', 'profile', 'addresses', 'preferences', 'password_change', 'notifications']:
        check(client, route)
    if role == 'customer':
        for route in ['cart', 'orders', 'bookings', 'favorites', 'payments', 'complaints']:
            check(client, route)
        check(client, 'book_chef', [Chef.objects.first().slug])
        check(client, 'order_detail', [user.orders.first().pk])
        check(client, 'booking_detail', [user.bookings.first().pk])
    if role == 'restaurant':
        for route in ['restaurant_dashboard', 'restaurant_menu', 'restaurant_profile', 'create_dish', 'orders', 'report_csv']:
            check(client, route)
        check(client, 'edit_dish', [Dish.objects.filter(restaurant__owner=user).first().pk])
        check(client, 'partner_settings', ['hours'])
        check(client, 'partner_settings', ['options'])
    if role == 'chef':
        for route in ['chef_dashboard', 'chef_profile', 'chef_calendar', 'packages', 'bookings', 'report_csv']:
            check(client, route)
        check(client, 'partner_settings', ['availability'])
    if role == 'shipper':
        check(client, 'delivery_dashboard')
        check(client, 'orders')
        check(client, 'partner_settings', ['delivery'])
    if role == 'admin':
        check(client, 'admin_dashboard')
        check(client, 'report_csv')
        for key, (model, _title, fields, _cols) in REGISTRY.items():
            check(client, 'manage_list', [key])
            if fields is not None:
                obj = model.objects.first()
                if obj:
                    check(client, 'manage_edit', [key, obj.pk])
                if key not in ['user', 'review', 'complaint']:
                    check(client, 'manage_create', [key])
(ROOT / 'docs/PAGE_CHECK_RESULTS.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
failed = [r for r in results if not r['pass']]
print(f'Checked {len(results)} pages, failed {len(failed)}')
for result in failed:
    print(json.dumps(result, ensure_ascii=False))
sys.exit(bool(failed))

def navigation(request):
    from django.conf import settings
    from .location import current_location, current_label
    common = {'demo_mode': settings.DEMO_MODE, 'email_verification': settings.EMAIL_VERIFICATION, 'chat_enabled': settings.CHAT_ENABLED, 'chat_ai': settings.CHAT_AI,
              'chat_backend': settings.CHAT_BACKEND_RESOLVED,
              'service_areas': settings.SERVICE_AREAS, 'has_location': current_location(request) is not None,
              'location_label': current_label(request)}
    if not request.user.is_authenticated:
        return {**common, 'cart_count': 0, 'unread_count': 0, 'can_order': True, 'workspace_url': None, 'first_order_offer': True}
    from django.urls import reverse
    # Partners and admins share the public header; customer-only links (cart, complaints, chef booking) are hidden for them.
    approved = request.user.role == 'admin' or request.user.approval == 'approved'
    workspace = WORKSPACES.get(request.user.role) if approved else None
    customer = request.user.role == 'customer'
    if customer and not common['location_label'] and not common['has_location']:
        # No location chosen yet: label the header with the customer's default address instead of "Chọn địa chỉ".
        default = request.user.addresses.filter(is_default=True).first()
        if default:
            common['location_label'] = f'{default.street}, {default.district}'
    # Customers get the floating cart bar (one restaurant per cart, like ShopeeFood/GrabFood); others just a zero count.
    import json
    from apps.commerce.services import cart_summary
    summary = cart_summary(request.user) if customer else None
    return {**common, 'cart_count': summary['count'] if summary else 0, 'cart_summary': summary,
        'cart_quantities_json': json.dumps({str(k): v for k, v in summary['quantities'].items()}) if summary else '{}',
        'unread_count': request.user.notifications.filter(read=False).count(),
        # Shippers share their GPS position only while they hold a delivery (one query, evaluated where the template asks).
        'shipper_tracking': (lambda: request.user.deliveries.filter(status__in=('ready_for_pickup', 'picked_up', 'delivering')).exists())
                            if request.user.role == 'shipper' else False,
        'can_order': customer, 'first_order_offer': customer and not request.user.orders.exists(), 'workspace_url': reverse(workspace) if workspace else None,
        # A callable: the template only evaluates it (one query) where the location picker renders it.
        'saved_places': lambda: [{'label': a.label, 'address': f'{a.street}, {a.district}', 'lat': float(a.latitude), 'lng': float(a.longitude)}
                         for a in request.user.addresses.order_by('-is_default', 'pk')[:5]]}


WORKSPACES = {'restaurant': 'restaurant_dashboard', 'chef': 'chef_dashboard', 'shipper': 'delivery_dashboard', 'admin': 'admin_dashboard'}

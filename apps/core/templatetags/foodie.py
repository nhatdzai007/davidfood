from django import template
from datetime import datetime, date, time
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse
from apps.core import money
register = template.Library()


@register.filter
def vnd(value):
    return money.vnd(value)


@register.filter
def number(value):
    """Integer with Vietnamese thousands separators, e.g. 1250 -> 1.250."""
    try:
        float(value)
    except (ValueError, TypeError):
        return value
    return money.group(value)


@register.filter
def lookup(value, key):
    display = getattr(value, f'get_{key}_display', None)
    result = display() if display else getattr(value, key, '')
    if isinstance(result, bool):
        return 'Có' if result else 'Không'
    return result


@register.simple_tag
def admin_cell(obj, column):
    """Format model values without turning untrusted text into HTML."""
    value = getattr(obj, column, None)
    if value is None or value == '':
        return format_html('<span class="admin-empty-value">{}</span>', '—')
    display = getattr(obj, f'get_{column}_display', None)
    label = display() if display else value
    if isinstance(value, bool):
        labels = {'available': ('Đang mở', 'Tạm ngừng'), 'is_active': ('Hoạt động', 'Đã khóa'),
                  'active': ('Hoạt động', 'Tạm ngừng'), 'approved': ('Đã duyệt', 'Chờ duyệt'),
                  'read': ('Đã đọc', 'Chưa đọc'), 'visible': ('Hiển thị', 'Đã ẩn'),
                  'accepting_orders': ('Nhận đơn', 'Tạm ngừng')}
        yes, no = labels.get(column, ('Có', 'Không'))
        return format_html('<span class="admin-badge {}"><span></span>{}</span>', 'success' if value else 'neutral', yes if value else no)
    if column in ('status', 'approval'):
        if not display:
            label = {'pending': 'Chờ xử lý', 'success': 'Thành công', 'failed': 'Thất bại',
                     'refunded': 'Đã hoàn trả demo'}.get(value, value)
        return format_html('<span class="admin-badge {}"><span></span>{}</span>', value, label)
    if isinstance(value, datetime):
        value = timezone.localtime(value) if timezone.is_aware(value) else value
        return format_html('<span class="admin-date">{}<small>{}</small></span>', value.strftime('%d/%m/%Y'), value.strftime('%H:%M') + ' · Giờ Việt Nam')
    if isinstance(value, date):
        return value.strftime('%d/%m/%Y')
    if isinstance(value, time):
        return value.strftime('%H:%M')
    if column in ('total', 'price', 'base_price', 'amount', 'income'):
        return format_html('<span class="admin-money">{}</span>', vnd(value))
    if column in ('stock', 'quantity', 'sold'):
        return number(value)
    if column == 'stars':
        return format_html('<span class="admin-rating">{} ★</span>', value)
    text = str(label)
    return text[:97] + '…' if len(text) > 100 else text


@register.inclusion_tag('dashboard/admin_navigation.html', takes_context=True)
def admin_navigation(context):
    from apps.core.admin_ui import GROUPS
    from apps.core.management_registry import REGISTRY
    path = context['request'].path
    groups = []
    for name, icon, entries in GROUPS:
        links = []
        for kind, item_icon in entries:
            url = reverse('manage_list', args=[kind])
            links.append({'title': REGISTRY[kind][1], 'icon': item_icon, 'url': url,
                          'active': path.startswith(url) or context.get('admin_detail_kind') == kind})
        groups.append({'title': name, 'icon': icon, 'links': links, 'active': any(link['active'] for link in links)})
    return {'groups': groups, 'dashboard_active': path == reverse('admin_dashboard')}

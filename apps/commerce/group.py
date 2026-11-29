"""Đặt món cho nhóm: một người chọn món cho từng thành viên, hệ thống gợi ý cho người tiếp theo, thanh toán một lần."""
from decimal import Decimal
from django.db import transaction
from django.db.models import Count
from django.core.exceptions import ValidationError
from apps.catalog.models import Dish
from .models import OrderItem
from .services import add_to_cart

UNASSIGNED = 'Chưa chia phần'


def group_items(items):
    """Group cart/order items by person, keeping the order people were added; each group carries its own subtotal."""
    groups = {}
    for item in items:
        group = groups.setdefault(item.person, {'person': item.person or UNASSIGNED, 'key': item.person, 'items': [], 'subtotal': Decimal(0)})
        group['items'].append(item)
        group['subtotal'] += item.total
    return list(groups.values())


def next_person(groups):
    names = {g['key'] for g in groups}
    n = len([k for k in names if k]) + 1
    while f'Người {n}' in names:
        n += 1
    return f'Người {n}'


@transaction.atomic
def copy_person(user, source, target):
    """One click: give `target` the same dishes (and toppings) as `source`."""
    target = ' '.join(target.split())[:40]
    if not target or target == source:
        raise ValidationError('Hãy nhập tên người nhận phần ăn khác với người được sao chép.')
    items = list(user.cart.items.filter(person=source).prefetch_related('options'))
    if not items:
        raise ValidationError('Không tìm thấy món của người được sao chép.')
    for item in items:
        add_to_cart(user, item.dish_id, item.quantity, [o.pk for o in item.options.all()], note=item.note, person=target)
    return len(items)


@transaction.atomic
def assign_unassigned(user, person):
    """Start splitting: dishes already in the cart become `person`'s share."""
    person = ' '.join(person.split())[:40]
    if not person:
        raise ValidationError('Hãy nhập tên người ăn.')
    return user.cart.items.filter(person='').update(person=person)


def suggestions_for_next(items, limit=4):
    """Dishes for the next member from the same restaurant: often ordered together with the cart, same style, similar price."""
    if not items:
        return []
    restaurant = items[0].dish.restaurant
    in_cart = {i.dish_id for i in items}
    categories = {i.dish.category_id for i in items}
    people = len({i.person for i in items if i.person}) or 1
    per_person = sum((i.total for i in items), Decimal(0)) / people
    together = dict(OrderItem.objects.filter(order__restaurant=restaurant, order__items__dish_id__in=in_cart)
                    .exclude(dish_id__in=in_cart).values('dish_id').annotate(n=Count('order', distinct=True)).values_list('dish_id', 'n'))
    scored = []
    for dish in Dish.objects.filter(restaurant=restaurant, available=True, stock__gt=0).exclude(pk__in=in_cart).select_related('category'):
        co = together.get(dish.pk, 0)
        closeness = max(0, 1 - abs(float(dish.price) - float(per_person)) / float(per_person or 1))
        score = min(co, 5) * 2 + (1.5 if dish.category_id in categories else 0) + closeness
        if co:
            reason = 'Khách khác hay gọi cùng các món trong giỏ'
        elif dish.category_id in categories:
            reason = f'Cùng kiểu {dish.category.name.lower()} với phần đã chọn'
        else:
            reason = 'Đổi vị cho cả nhóm'
        if closeness >= .7:
            reason += ', giá tương đương mỗi phần'
        scored.append((score, dish.pk, dish, reason))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [{'dish': dish, 'reason': reason} for _, _, dish, reason in scored[:limit]]

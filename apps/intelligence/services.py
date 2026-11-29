import unicodedata
from decimal import Decimal
from django.db.models import Avg, Sum, Q
from django.core.exceptions import ValidationError
from apps.catalog.models import Dish, Favorite
from apps.accounts.models import Preference
from apps.commerce.services import haversine
from apps.core.models import SystemSetting
from .models import RecommendationQuery, RecommendationResult, RecommendationFeedback, Interaction

WEIGHTS = {'preference': .30, 'budget': .20, 'distance': .15, 'rating': .15, 'popularity': .10, 'history': .10}


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().replace('đ', 'd')) if unicodedata.category(c) != 'Mn')


def servings(adults, children=0):
    """Adult-equivalent portions: each child counts as `child_portion` (default half) of an adult serving."""
    child_portion = Decimal(SystemSetting.get_value('child_portion', '0.5'))
    return Decimal(adults) + Decimal(children) * child_portion


def servings_label(adults, children=0):
    portions = servings(adults, children)
    label = f'{adults} người lớn' + (f', {children} trẻ em' if children else '')
    return label + (f' ≈ {portions.normalize():f} suất' if children else '')


def recommend(user, criteria):
    budget = Decimal(str(criteria.get('budget', 100000)))
    people = int(criteria.get('people', 1))
    children = int(criteria.get('children') or 0)
    max_distance = float(criteria.get('distance', 10))
    if budget <= 0 or not 1 <= people <= 100 or not 0 <= children <= 50 or people + children > 100 or max_distance <= 0:
        raise ValidationError('Ngân sách, số người và khoảng cách phải hợp lệ.')
    latitude, longitude = criteria.get('latitude'), criteria.get('longitude')
    if (latitude is None) != (longitude is None):
        raise ValidationError('Cần cung cấp đủ vĩ độ và kinh độ.')
    has_location = latitude is not None
    if has_location:
        try:
            latitude, longitude = float(latitude), float(longitude)
        except (TypeError, ValueError):
            raise ValidationError('Tọa độ vị trí không hợp lệ.')
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValidationError('Tọa độ vị trí không hợp lệ.')
    each_budget = budget / servings(people, children)
    is_user = user and user.is_authenticated
    preference = Preference.objects.filter(user=user).prefetch_related('categories').first() if is_user else None
    category_ids = set(preference.categories.values_list('id', flat=True)) if preference else set()
    requested_category = criteria.get('category')
    if requested_category:
        category_ids.add(int(requested_category))
    avoid_text = ','.join(filter(None, [criteria.get('avoid', ''), preference.avoid if preference else '']))
    avoided = [normalized(x.strip()) for x in avoid_text.split(',') if x.strip()]
    vegetarian = criteria.get('vegetarian', False) or bool(preference and preference.vegetarian)
    taste = criteria.get('taste') or (preference.taste if preference else '')
    history = set(Interaction.objects.filter(user=user).values_list('dish_id', flat=True)) if is_user else set()
    favorites = set(Favorite.objects.filter(user=user).values_list('dish_id', flat=True)) if is_user else set()
    feedback = {}
    if is_user:
        for dish_id, liked in RecommendationFeedback.objects.filter(user=user).order_by('created_at').values_list('result__dish_id', 'liked'):
            feedback[dish_id] = liked
    dishes = Dish.objects.filter(available=True, stock__gt=0, restaurant__approved=True,
        restaurant__accepting_orders=True, price__lte=each_budget).select_related('restaurant__owner', 'category').prefetch_related('restaurant__opening_hours')
    if vegetarian:
        dishes = dishes.filter(vegetarian=True)
    if criteria.get('district'):
        dishes = dishes.filter(restaurant__district=criteria['district'])
    dishes = dishes.annotate(review_avg=Avg('order_items__order__review__stars'), popularity=Sum('order_items__quantity', filter=Q(order_items__order__status='completed')))
    candidates = list(dishes)
    max_pop = max([d.popularity or 0 for d in candidates] + [1])
    weights = {key: max(0, float(SystemSetting.get_value('weight_' + key, str(value)))) for key, value in WEIGHTS.items()}
    weight_total = sum(weights.values()) or 1
    ranked = []
    for dish in candidates:
        if not dish.restaurant.is_open:
            continue
        distance = None
        if has_location:
            distance = haversine(latitude, longitude, dish.restaurant.latitude, dish.restaurant.longitude)
            if distance > min(max_distance, dish.restaurant.service_radius):
                continue
        # Unknown ingredients are excluded whenever an avoidance constraint is supplied.
        if avoided and (not dish.ingredients_complete or any(x in normalized(dish.ingredients + ',' + dish.allergens) for x in avoided)):
            continue
        if criteria.get('meal') and criteria['meal'] not in dish.meal:
            continue
        calories = criteria.get('calories')
        if calories and (dish.calories is None or dish.calories > int(calories)):
            continue
        pref_score = .5 if not category_ids and not taste else (.6 if dish.category_id in category_ids else .1) + (.4 if normalized(taste) in normalized(dish.taste) and taste else 0)
        history_score = .5 if not history else (1 if dish.pk in history or dish.pk in favorites else .3)
        if dish.pk in feedback:
            history_score = 1 if feedback[dish.pk] else 0
            pref_score = min(1, pref_score + .2) if feedback[dish.pk] else max(0, pref_score - .3)
        components = {'preference': min(1, pref_score), 'budget': max(0, 1 - float(dish.price / each_budget) * .5),
            'distance': max(0, 1 - distance / max_distance) if distance is not None else .5, 'rating': float(dish.review_avg or 2.5) / 5,
            'popularity': min(1, (dish.popularity or 0) / max_pop), 'history': history_score}
        score = sum(weights[k] * components[k] for k in weights) / weight_total * 100
        reasons = [f'Trong ngân sách {each_budget:,.0f}đ/suất người lớn' + (f' ({servings_label(people, children)})' if children else '')]
        reasons.append(f'Cách vị trí chọn khoảng {distance:.1f} km (đường chim bay)' if distance is not None else 'Chưa có vị trí; gợi ý dựa trên khẩu vị và ngân sách')
        if dish.category_id in category_ids:
            reasons.append('Thuộc danh mục yêu thích')
        if dish.review_avg:
            reasons.append(f'Khách đánh giá {dish.review_avg:.1f}/5')
        warning = '' if dish.ingredients_complete else 'Thành phần chưa được khai báo đầy đủ. Hãy xác nhận với nhà hàng.'
        ranked.append((dish, score, components, reasons, warning))
    ranked.sort(key=lambda x: (-x[1], x[0].pk))
    selected, counts = [], {}
    for candidate in ranked:
        category = candidate[0].category_id
        if counts.get(category, 0) >= 3:
            continue
        selected.append(candidate)
        counts[category] = counts.get(category, 0) + 1
        if len(selected) == 10:
            break
    query = RecommendationQuery.objects.create(user=user if is_user else None,
        criteria={k: str(v) if isinstance(v, Decimal) else v for k, v in criteria.items()})
    results = [RecommendationResult.objects.create(query=query, dish=d, score=round(score, 3), components=comps,
        reasons=reasons, warning=warning) for d, score, comps, reasons, warning in selected]
    return query, results


LUNCH_HOURS = range(10, 15)
# Bữa trưa thuộc danh mục X -> bữa tối nên đổi sang các danh mục này (theo slug).
DINNER_PAIRING = {
    'com': ['bun', 'pho', 'lau', 'healthy', 'hai-san'], 'pho': ['com', 'nuong', 'healthy'], 'bun': ['com', 'nuong', 'healthy'],
    'mi': ['com', 'lau', 'healthy'], 'nuong': ['healthy', 'do-chay', 'pho'], 'lau': ['healthy', 'do-chay', 'bun'],
    'hai-san': ['healthy', 'do-chay', 'com'], 'an-vat': ['com', 'healthy', 'pho'], 'mon-au': ['mon-viet', 'com', 'bun'],
    'mon-han': ['mon-viet', 'pho', 'healthy'], 'mon-nhat': ['mon-viet', 'com', 'lau'], 'healthy': ['com', 'nuong', 'lau'],
    'do-chay': ['com', 'bun', 'healthy'], 'mon-viet': ['mon-han', 'mon-nhat', 'healthy'], 'combo-gia-dinh': ['healthy', 'pho', 'bun'],
}
NOT_A_DINNER = ['do-uong', 'trang-mieng', 'an-sang']


def dinner_after_lunch(user, limit=4):
    """'Trưa ăn X thì tối ăn Y': suggest dinner dishes that complement the customer's latest lunch order."""
    if not (user and user.is_authenticated and user.role == 'customer'):
        return None
    from django.utils import timezone
    from apps.commerce.models import Order
    recent = Order.objects.filter(customer=user).exclude(status__in=['cancelled', 'rejected']).order_by('-created_at')[:30]
    lunch = next((o for o in recent if timezone.localtime(o.created_at).hour in LUNCH_HOURS), None)
    if not lunch:
        return None
    items = list(lunch.items.select_related('dish__category'))
    eaten = {i.dish_id for i in items}
    lunch_categories = {i.dish.category.slug for i in items}
    calories = sum((i.dish.calories or 0) * i.quantity for i in items)
    heavy = calories >= 700 or any(i.dish.taste in ('Đậm đà', 'Cay') for i in items)
    preferred = {slug for c in lunch_categories for slug in DINNER_PAIRING.get(c, [])} - lunch_categories
    candidates = (Dish.objects.filter(available=True, stock__gt=0, restaurant__approved=True, restaurant__accepting_orders=True, meal__icontains='tối')
                  .exclude(pk__in=eaten).exclude(category__slug__in=list(lunch_categories) + NOT_A_DINNER)
                  .select_related('restaurant', 'category').annotate(popularity=Sum('order_items__quantity', filter=Q(order_items__order__status='completed'))))
    max_pop = max([d.popularity or 0 for d in candidates] + [1])
    lunch_label = ', '.join(dict.fromkeys(i.name for i in items))
    scored = []
    for dish in candidates:
        light = dish.taste == 'Thanh đạm' or dish.vegetarian or (dish.calories is not None and dish.calories <= 500)
        score = (3 if dish.category.slug in preferred else 0) + (2 if heavy and light else 0) + (dish.popularity or 0) / max_pop
        if dish.category.slug in preferred:
            reason = f'Trưa đã ăn {lunch_label}, tối đổi vị sang {dish.category.name.lower()}'
        else:
            reason = f'Khác hẳn bữa trưa ({lunch_label})'
        if heavy and light:
            reason += '; nhẹ bụng hơn sau bữa trưa đậm vị'
        scored.append((score, dish.pk, dish, reason))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return {'lunch': lunch, 'lunch_label': lunch_label, 'today': timezone.localdate(lunch.created_at) == timezone.localdate(),
            'items': [{'dish': dish, 'reason': reason} for _, _, dish, reason in scored[:limit]]}


def suggest_menu(user, criteria):
    # Ingredients estimates use 45% of seeded dish price per serving. Labor is separate.
    query, results = recommend(user, {**criteria, 'budget': criteria['budget'], 'people': 1, 'children': 0})
    remaining = Decimal(str(criteria['budget']))
    portions = servings(int(criteria.get('people', 1)), int(criteria.get('children') or 0))
    menu, categories = [], set()
    for result in results:
        estimate = (result.dish.price * Decimal('.45') * portions).quantize(Decimal('1'))
        if estimate <= remaining and result.dish.category_id not in categories:
            menu.append({'dish': result.dish, 'estimate': estimate, 'result': result})
            remaining -= estimate
            categories.add(result.dish.category_id)
        if len(menu) == 6:
            break
    return query, menu

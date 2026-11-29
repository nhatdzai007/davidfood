from django.db.models import Q, Avg, Sum, F, Case, Count, IntegerField, Value, When
from apps.commerce.services import haversine
from .models import Dish


def _origin(params, origin):
    """Point to measure distances from: explicit latitude/longitude params, else the visitor's position (no fixed default)."""
    try:
        if params.get('latitude') not in (None, '') and params.get('longitude') not in (None, ''):
            return float(params['latitude']), float(params['longitude'])
    except (TypeError, ValueError):
        return None
    return tuple(origin[:2]) if origin else None


def search_dishes(params, origin=None):
    """`origin` is (lat, lng) of the visitor; without any position, distance sorting/filtering is skipped."""
    dishes =Dish.objects.filter(restaurant__approved=True).select_related('restaurant__owner', 'category')
    if params.get('q'):
        dishes = dishes.filter(Q(name__icontains=params['q']) | Q(restaurant__name__icontains=params['q']) | Q(ingredients__icontains=params['q']))
    for key, lookup in [('category', 'category__slug'), ('restaurant', 'restaurant__slug'), ('district', 'restaurant__district')]:
        if params.get(key):
            dishes = dishes.filter(**{lookup: params[key]})
    for key, lookup in [('min_price', 'price__gte'), ('max_price', 'price__lte'), ('prep', 'prep_minutes__lte')]:
        try:
            if params.get(key):
                dishes = dishes.filter(**{lookup: max(0, int(params[key]))})
        except (ValueError, TypeError):
            continue
    if params.get('vegetarian'):
        dishes = dishes.filter(vegetarian=True)
    if params.get('available'):
        dishes = dishes.filter(available=True, stock__gt=0, restaurant__accepting_orders=True)
    if params.get('promo'):
        dishes = dishes.filter(original_price__gt=F('price'))
    if params.get('meal'):
        dishes = dishes.filter(meal__icontains=params['meal'])
    dishes = dishes.annotate(avg_rating=Avg('order_items__order__review__stars'), sold_count=Sum('order_items__quantity', filter=Q(order_items__order__status='completed')))
    try:
        if params.get('rating'):
            dishes = dishes.filter(avg_rating__gte=float(params['rating']))
    except ValueError:
        dishes = dishes.none()
    sort = params.get('sort', 'popular')
    ordering = {'price': 'price', '-price': '-price', 'rating': '-avg_rating', 'new': '-created_at', 'popular': '-sold_count'}
    point = _origin(params, origin) if (sort == 'distance' or params.get('distance')) else None
    if point:
        results = list(dishes)
        for dish in results:
            dish.distance_km = haversine(point[0], point[1], dish.restaurant.latitude, dish.restaurant.longitude)
        if params.get('distance'):
            try:
                results = [d for d in results if d.distance_km <= float(params['distance'])]
            except ValueError:
                results = []
        return sorted(results, key=lambda d: d.distance_km)
    return dishes.order_by(ordering.get(sort, '-sold_count'), 'pk')


SIDE_CATEGORIES = ('do-uong', 'trang-mieng', 'an-vat')   # what people add to a meal: drinks, desserts, snacks


def more_from_restaurant(restaurant, exclude=(), limit=4, sides_first=False):
    """Other dishes of the same restaurant to add to the same order (one order = one restaurant, one delivery).
    Best sellers first; with `sides_first` (cart page) drinks, desserts and snacks come before main dishes."""
    dishes = (restaurant.dishes.filter(available=True, stock__gt=0).exclude(pk__in=list(exclude)).select_related('restaurant', 'category')
              .annotate(sold=Count('order_items', filter=Q(order_items__order__status='completed'))))
    order = ['-sold', 'price']
    if sides_first:
        dishes = dishes.annotate(side=Case(When(category__slug__in=SIDE_CATEGORIES, then=Value(1)), default=Value(0), output_field=IntegerField()))
        order = ['-side'] + order
    return list(dishes.order_by(*order)[:limit])

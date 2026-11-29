from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET, require_POST
from django.db.models import F, Q, Avg
from django.utils import timezone
from apps.accounts.permissions import role_required
from apps.commerce.services import haversine
from apps.core.client_ip import rate_limit_ip
from apps.core.location import visitor_location
from apps.core.models import Banner, Review
from apps.intelligence.models import Interaction
from apps.intelligence.services import dinner_after_lunch
from apps.chefs.offers import chef_offer
from apps.commerce.models import CartItem
from .models import Dish, Category, Restaurant, Favorite
from .selectors import search_dishes
from . import nearby


# Only the first view of the map when the visitor picks a point by hand; never assumed to be where they are.
CITY_VIEW = {'lat': 21.0285, 'lng': 105.8542}


def by_distance(restaurants, origin):
    """Restaurants nearest first, each with `distance_km`; unchanged order when the visitor's position is unknown."""
    restaurants = list(restaurants)
    if origin:
        for r in restaurants:
            r.distance_km = haversine(origin[0], origin[1], r.latitude, r.longitude)
        restaurants.sort(key=lambda r: r.distance_km)
    return restaurants


def home(request):
    dishes = search_dishes({'available': '1'})[:8]
    from apps.chefs.models import Chef
    partners = Restaurant.objects.filter(approved=True, source='partner')
    origin = visitor_location(request)
    return render(request, 'public/home.html', {'categories': Category.objects.all()[:10], 'dishes': dishes,
        'restaurants': by_distance(partners, origin)[:4] if origin else partners[:4], 'chefs': Chef.objects.filter(approved=True)[:3],
        'banners': Banner.objects.filter(active=True)[:3], 'reviews': Review.objects.filter(visible=True).select_related('user')[:3],
        'dinner': dinner_after_lunch(request.user)})


def dishes(request):
    results = search_dishes(request.GET, origin=visitor_location(request))
    page =Paginator(results, 12).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'public/dishes.html', {'page_obj': page, 'categories': Category.objects.all(),
        'restaurants': Restaurant.objects.filter(approved=True, source='partner'), 'query_string': params.urlencode(),
        'districts': Restaurant.objects.values_list('district', flat=True).distinct()})


def dish_detail(request, slug):
    dish = get_object_or_404(Dish.objects.select_related('restaurant__owner', 'category'), slug=slug, restaurant__approved=True)
    if request.user.is_authenticated:
        Interaction.objects.create(user=request.user, dish=dish, kind='view')
    reviews = Review.objects.filter(order__items__dish=dish, visible=True).select_related('user').distinct()
    people = []
    if request.user.is_authenticated and request.user.role == 'customer':
        people = list(dict.fromkeys(p for p in CartItem.objects.filter(cart__user=request.user).order_by('pk').values_list('person', flat=True) if p))
    from .selectors import more_from_restaurant
    return render(request, 'public/dish_detail.html', {'dish': dish,
        'related': Dish.objects.filter(category=dish.category, available=True, restaurant__approved=True).exclude(restaurant=dish.restaurant)[:4],
        'same_restaurant': more_from_restaurant(dish.restaurant, [dish.pk], 4) if dish.restaurant.source == 'partner' else [],
        'reviews': reviews, 'is_favorite': request.user.is_authenticated and Favorite.objects.filter(user=request.user, dish=dish).exists(),
        'chef_offer': chef_offer(dish), 'group_people': people, 'next_person': f'Người {len(people) + 1}'})


def restaurants(request):
    items = Restaurant.objects.filter(approved=True).select_related('owner').order_by('-source', 'pk')  # partners first
    if request.GET.get('q'):
        items = items.filter(Q(name__icontains=request.GET['q']) | Q(cuisine__icontains=request.GET['q']))
    if request.GET.get('district'):
        items = items.filter(district=request.GET['district'])
    if request.GET.get('cuisine'):
        items = items.filter(cuisine=request.GET['cuisine'])
    if request.GET.get('partner') == '1':
        items = items.filter(source='partner')
    if request.GET.get('open_now') == '1':
        now = timezone.localtime()
        items = items.filter(source='partner', accepting_orders=True, owner__is_active=True, owner__approval='approved',
                             opening_hours__weekday=now.weekday(), opening_hours__opens__lte=now.time(),
                             opening_hours__closes__gte=now.time())
    items = items.annotate(avg_rating=Avg('orders__review__stars', filter=Q(orders__review__visible=True)))
    try:
        if request.GET.get('min_rating'):
            items = items.filter(avg_rating__gte=float(request.GET['min_rating']))
    except ValueError:
        items = items.none()
    sort = request.GET.get('sort')
    origin = visitor_location(request)
    if sort == 'rating':
        items = items.order_by(F('avg_rating').desc(nulls_last=True), 'pk')
    elif sort == 'name':
        items = items.order_by('name')
    elif origin:  # nearest first, around where the visitor is right now
        items = by_distance(items, origin)
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'public/restaurants.html', {'page_obj': Paginator(items, 12).get_page(request.GET.get('page')),
        'districts': Restaurant.objects.values_list('district', flat=True).distinct().order_by('district'),
        'cuisines': Restaurant.objects.filter(approved=True).values_list('cuisine', flat=True).distinct().order_by('cuisine'),
        'located': origin[2] if origin and sort not in ('rating', 'name') else None, 'query_string': query.urlencode()})


def restaurant_detail(request, slug):
    restaurant = get_object_or_404(Restaurant, slug=slug, approved=True)
    return render(request, 'public/restaurant_detail.html', {'restaurant': restaurant,
        'dishes': restaurant.dishes.filter(available=True).select_related('restaurant', 'category'),
        'reviews': Review.objects.filter(order__restaurant=restaurant, visible=True).select_related('user')[:20]})


def nearby_map(request):
    """The page locates the visitor itself on every visit; `start` is only the view for picking a point by hand."""
    start, saved = dict(CITY_VIEW), None
    if request.user.is_authenticated:
        address = request.user.addresses.order_by('-is_default', 'pk').first()
        if address:
            start = {'lat': float(address.latitude), 'lng': float(address.longitude)}
            saved = {**start, 'label': f'{address.label} · {address.street}, {address.district}'}
    return render(request, 'public/nearby_map.html', {'start': start, 'saved_address': saved, 'kinds': nearby.KINDS})


@require_GET
def nearby_api(request):
    ip = rate_limit_ip(request)  # IPv6 counted per /64
    hits_key = f'nearby:hits:{ip}'
    cache.add(hits_key, 0, 60)
    try:
        hits = cache.incr(hits_key)
    except ValueError:  # expired between add and incr
        hits = 1
    if hits > 30:
        return JsonResponse({'error': 'Bạn tìm quá nhanh, vui lòng thử lại sau ít phút.'}, status=429)
    try:
        lat, lng = float(request.GET['lat']), float(request.GET['lng'])
        radius = int(request.GET.get('radius', 1500))
    except (KeyError, ValueError):
        return JsonResponse({'error': 'Tọa độ không hợp lệ.'}, status=400)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return JsonResponse({'error': 'Tọa độ không hợp lệ.'}, status=400)
    radius = max(300, min(5000, radius))
    data = {'foodie': nearby.foodie_dishes(lat, lng), 'source': 'OpenStreetMap'}
    try:
        data['places'] = nearby.real_places(lat, lng, radius)
    except ConnectionError:
        data.update(places=[], error='Không tải được dữ liệu nhà hàng từ OpenStreetMap. Vui lòng thử lại.')
    data['suggestions'] = nearby.dish_suggestions(data['places'])
    return JsonResponse(data)


@role_required('customer')
@require_POST
def favorite_toggle(request, pk):
    dish = get_object_or_404(Dish, pk=pk, restaurant__approved=True)
    favorite, created = Favorite.objects.get_or_create(user=request.user, dish=dish)
    if not created:
        favorite.delete()
    else:
        Interaction.objects.create(user=request.user, dish=dish, kind='like')
    messages.success(request, 'Đã lưu món yêu thích.' if created else 'Đã bỏ yêu thích.')
    return redirect('dish_detail', slug=dish.slug)


@role_required('customer')
def favorites(request):
    dishes = Dish.objects.filter(favorite__user=request.user).select_related('restaurant', 'category').order_by('-favorite__created_at')
    return render(request, 'public/dishes.html', {'page_obj': Paginator(dishes, 12).get_page(request.GET.get('page')), 'favorites_mode': True})

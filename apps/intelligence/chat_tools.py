"""Tools the AI consultant may call. Every tool only reads data, except `propose_add_to_cart`, which merely shows
the customer a button: nothing is ordered or added unless the customer clicks it themselves."""
import logging
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Avg, Q
from django.urls import reverse
from django.utils import timezone

from apps.catalog import nearby
from apps.catalog.models import Category, Dish, Restaurant
from apps.catalog.selectors import search_dishes
from apps.chefs.models import Chef, VEGETARIAN_TYPES
from apps.chefs.offers import chef_offer
from apps.commerce import services as commerce
from apps.commerce.models import Order, Voucher
from apps.core.models import SystemSetting
from .services import dinner_after_lunch, recommend, servings_label, suggest_menu
from apps.core.money import vnd as vnd_text

logger = logging.getLogger(__name__)
MAX_TEXT = 300  # untrusted, partner-written text (descriptions, bios) is clipped before it reaches the model


def _clip(text, n=MAX_TEXT):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= n else text[:n - 1] + '…'


def _money(value):
    return vnd_text(value or 0)


def _tool(name, description, properties, required=()):
    return {'name': name, 'description': description, 'eager_input_streaming': True,
            'input_schema': {'type': 'object', 'properties': properties, 'required': list(required), 'additionalProperties': False}}


TOOLS = [
    _tool('search_dishes', 'Tìm món ăn đang bán trên DavidFood. Gọi khi khách hỏi về món, giá, loại món, món chay, món theo khu vực '
          'hoặc muốn xem danh sách lựa chọn. Chỉ giới thiệu những món có trong kết quả.', {
              'query': {'type': 'string', 'description': 'Từ khóa: tên món, nguyên liệu hoặc tên nhà hàng, VD "phở", "gà"'},
              'category': {'type': 'string', 'description': 'Slug danh mục, xem get_store_info để biết danh sách'},
              'max_price': {'type': 'integer', 'minimum': 0, 'description': 'Giá tối đa mỗi phần (đồng)'},
              'vegetarian': {'type': 'boolean', 'description': 'true nếu chỉ lấy món chay'},
              'district': {'type': 'string', 'description': 'Khu vực nhà hàng, VD "Cầu Giấy"'},
              'meal': {'type': 'string', 'enum': ['sáng', 'trưa', 'tối']},
              'sort': {'type': 'string', 'enum': ['popular', 'rating', 'price', '-price'], 'description': 'Mặc định popular'},
              'limit': {'type': 'integer', 'minimum': 1, 'maximum': 8}}),
    _tool('get_dish_details', 'Xem chi tiết một món: thành phần, dị ứng, topping, giờ bán, tồn kho, nhà hàng. Gọi trước khi '
          'trả lời câu hỏi về thành phần / dị ứng hoặc trước khi đề xuất thêm món vào giỏ.', {
              'dish_id': {'type': 'integer', 'minimum': 1}}, ['dish_id']),
    _tool('recommend_meal', 'Thuật toán gợi ý của DavidFood: chấm điểm món theo ngân sách, số người lớn / trẻ em (trẻ em tính '
          'một phần suất), khẩu vị, món chay, thành phần cần tránh, bữa ăn và vị trí. Gọi khi khách nhờ chọn món theo tiêu chí.', {
              'budget': {'type': 'integer', 'minimum': 1000, 'description': 'Tổng ngân sách cho cả bữa (đồng)'},
              'adults': {'type': 'integer', 'minimum': 1, 'maximum': 100},
              'children': {'type': 'integer', 'minimum': 0, 'maximum': 50, 'description': 'Trẻ em dưới 12 tuổi'},
              'taste': {'type': 'string', 'enum': ['Đậm đà', 'Thanh đạm', 'Cay', 'Ngọt']},
              'vegetarian': {'type': 'boolean'},
              'avoid': {'type': 'string', 'description': 'Thành phần cần tránh, phân cách dấu phẩy, VD "đậu phộng, tôm"'},
              'meal': {'type': 'string', 'enum': ['sáng', 'trưa', 'tối']},
              'max_distance_km': {'type': 'integer', 'minimum': 1, 'maximum': 50}}, ['budget', 'adults']),
    _tool('plan_chef_menu', 'Lên thực đơn để thuê đầu bếp nấu tại nhà và ước tính chi phí nguyên liệu theo số suất. Gọi khi '
          'khách muốn tổ chức bữa ăn, tiệc, cỗ tại nhà.', {
              'budget': {'type': 'integer', 'minimum': 1000, 'description': 'Ngân sách nguyên liệu (đồng)'},
              'adults': {'type': 'integer', 'minimum': 1, 'maximum': 100},
              'children': {'type': 'integer', 'minimum': 0, 'maximum': 50},
              'vegetarian': {'type': 'boolean'}}, ['budget', 'adults']),
    _tool('suggest_dinner', 'Gợi ý bữa tối dựa trên món khách đã đặt buổi trưa (cần đăng nhập). Gọi khi khách hỏi "tối nay ăn gì".', {}),
    _tool('find_restaurants', 'Tìm nhà hàng đối tác trên DavidFood theo tên, loại ẩm thực hoặc khu vực.', {
              'query': {'type': 'string'}, 'district': {'type': 'string'}, 'open_now': {'type': 'boolean'}}),
    _tool('nearby_real_places', 'Liệt kê quán ăn THỰC TẾ (dữ liệu OpenStreetMap) gần vị trí của khách. Chỉ dùng khi khách hỏi quán '
          'quanh đây; các quán này không đặt được qua DavidFood.', {
              'radius_m': {'type': 'integer', 'minimum': 300, 'maximum': 5000}}),
    _tool('find_chefs', 'Tìm đầu bếp nấu tại nhà. vegetarian: "pure" = thuần chay (cỗ chay, đền chùa), "capable" = nấu mặn có '
          'thể nấu chay, "any" = có nấu chay.', {
              'query': {'type': 'string', 'description': 'Tên hoặc chuyên môn'},
              'district': {'type': 'string'},
              'vegetarian': {'type': 'string', 'enum': ['pure', 'capable', 'any']},
              'max_price': {'type': 'integer', 'minimum': 0, 'description': 'Giá khởi điểm tối đa (đồng)'}}),
    _tool('chef_offer_for_dish', 'So sánh chi phí đặt món với thuê đầu bếp nấu chính món đó tại nhà cho N người.', {
              'dish_id': {'type': 'integer', 'minimum': 1}, 'people': {'type': 'integer', 'minimum': 1, 'maximum': 50}}, ['dish_id']),
    _tool('list_promotions', 'Liệt kê mã giảm giá đang có hiệu lực.', {}),
    _tool('get_store_info', 'Chính sách của DavidFood: danh mục món, phí giao hàng, phương thức thanh toán, quy trình chuyển '
          'khoản VietQR, đặt nhóm, khẩu phần trẻ em, đặt lịch đầu bếp. Gọi khi khách hỏi cách dùng website.', {}),
    _tool('my_orders', 'Đơn hàng gần đây của CHÍNH khách đang trò chuyện (cần đăng nhập): trạng thái, tổng tiền, thanh toán.', {
              'code': {'type': 'string', 'description': 'Mã đơn cụ thể, VD DF3A9C…'},
              'limit': {'type': 'integer', 'minimum': 1, 'maximum': 10}}),
    _tool('my_cart', 'Giỏ hàng hiện tại của khách (cần đăng nhập), chia theo từng người nếu đặt nhóm.', {}),
    _tool('propose_add_to_cart', 'Hiện nút "Thêm vào giỏ" cho khách tự bấm. Tool KHÔNG tự thêm món. Chỉ gọi khi khách đã nói rõ '
          'muốn đặt món đó; với đặt nhóm, ghi tên người ăn vào person.', {
              'dish_id': {'type': 'integer', 'minimum': 1},
              'quantity': {'type': 'integer', 'minimum': 1, 'maximum': 20},
              'person': {'type': 'string', 'maxLength': 40, 'description': 'Phần ăn của ai, VD "Người 2"'},
              'note': {'type': 'string', 'maxLength': 120}}, ['dish_id', 'quantity']),
]
TOOL_SCHEMAS = {t['name']: t['input_schema'] for t in TOOLS}


class ToolError(Exception):
    """Shown to the model as an is_error tool_result so it can correct itself."""


# ------------------------------------------------------------------ input validation
_TYPES = {'string': str, 'integer': int, 'number': (int, float), 'boolean': bool}


def validate(name, args):
    """Strict validation: eager input streaming means the API no longer validates tool inputs for us."""
    schema = TOOL_SCHEMAS.get(name)
    if schema is None:
        raise ToolError(f'Tool không tồn tại: {name}')
    if not isinstance(args, dict):
        raise ToolError('Input phải là một object JSON.')
    props = schema['properties']
    unknown = set(args) - set(props)
    if unknown:
        raise ToolError(f'Tham số không hợp lệ: {", ".join(sorted(unknown))}')
    for key in schema['required']:
        if key not in args:
            raise ToolError(f'Thiếu tham số bắt buộc: {key}')
    for key, value in args.items():
        spec = props[key]
        expected = _TYPES[spec['type']]
        if isinstance(value, bool) and spec['type'] in ('integer', 'number') or not isinstance(value, expected):
            raise ToolError(f'{key} phải có kiểu {spec["type"]}.')
        if 'enum' in spec and value not in spec['enum']:
            raise ToolError(f'{key} phải là một trong {spec["enum"]}.')
        if 'minimum' in spec and value < spec['minimum'] or 'maximum' in spec and value > spec['maximum']:
            raise ToolError(f'{key} nằm ngoài khoảng cho phép.')
        if spec['type'] == 'string' and len(value) > spec.get('maxLength', 200):
            raise ToolError(f'{key} quá dài.')
    return args


# ------------------------------------------------------------------ serializers
def _dish_brief(dish):
    rating = getattr(dish, 'avg_rating', None)
    return {'dish_id': dish.pk, 'name': dish.name, 'url': reverse('dish_detail', args=[dish.slug]),
            'price': _money(dish.price), 'original_price': _money(dish.original_price) if dish.original_price else None,
            'restaurant': dish.restaurant.name, 'district': dish.restaurant.district, 'category': dish.category.name,
            'vegetarian': dish.vegetarian, 'taste': dish.taste, 'calories': dish.calories,
            'rating': round(float(rating), 1) if rating else None, 'in_stock': dish.available and dish.stock > 0}


def _require_customer(ctx):
    user = ctx['user']
    if not user.is_authenticated:
        raise ToolError('Khách chưa đăng nhập. Hãy mời khách đăng nhập tại /tai-khoan/dang-nhap/ để dùng chức năng này.')
    return user


# ------------------------------------------------------------------ tool implementations
def t_search_dishes(ctx, query='', category='', max_price=None, vegetarian=False, district='', meal='', sort='popular', limit=6):
    params = {'q': query.strip(), 'category': category, 'max_price': max_price, 'vegetarian': vegetarian, 'district': district,
              'meal': meal, 'sort': sort, 'available': '1'}
    dishes = list(search_dishes(params, origin=_location(ctx) if sort == 'distance' else None)[:limit])
    return {'count': len(dishes), 'dishes': [_dish_brief(d) for d in dishes],
            'note': None if dishes else 'Không có món phù hợp. Có thể nới tiêu chí (giá, danh mục, từ khóa).'}


def t_get_dish_details(ctx, dish_id):
    dish = (Dish.objects.filter(pk=dish_id, restaurant__approved=True).select_related('restaurant__owner', 'category')
            .annotate(avg_rating=Avg('order_items__order__review__stars')).first())
    if not dish:
        raise ToolError('Không tìm thấy món này.')
    return {**_dish_brief(dish), 'description': _clip(dish.description),
            'ingredients': _clip(dish.ingredients) or 'Nhà hàng chưa khai báo',
            'ingredients_complete': dish.ingredients_complete, 'allergens': _clip(dish.allergens, 160) or 'Chưa khai báo',
            'meal': dish.meal, 'prep_minutes': dish.prep_minutes, 'stock': dish.stock, 'restaurant_open_now': dish.restaurant.is_open,
            'options': [{'name': o.name, 'price': _money(o.price)} for o in dish.options.filter(available=True)]}


def _location(ctx):
    """Browser GPS shared in the chat (validated and rounded in the view), else the customer's saved address."""
    if ctx.get('location'):
        return ctx['location'][0], ctx['location'][1], 'vị trí hiện tại của bạn'
    user = ctx['user']
    if user.is_authenticated:
        address = user.addresses.order_by('-is_default', 'pk').first()
        if address:
            return float(address.latitude), float(address.longitude), address.district
    return None


def t_recommend_meal(ctx, budget, adults, children=0, taste='', vegetarian=False, avoid='', meal='', max_distance_km=10):
    criteria = {'budget': budget, 'people': adults, 'children': children, 'taste': taste, 'vegetarian': vegetarian,
                'avoid': avoid, 'meal': meal, 'distance': max_distance_km}
    loc = _location(ctx)
    if loc:
        criteria.update(latitude=loc[0], longitude=loc[1])
    try:
        _, results = recommend(ctx['user'], criteria)
    except ValidationError as error:
        raise ToolError(' '.join(error.messages))
    return {'portions': servings_label(adults, children), 'uses_customer_address': bool(loc),
            'results': [{**_dish_brief(r.dish), 'match_percent': round(float(r.score)), 'reasons': r.reasons, 'warning': r.warning}
                        for r in results[:6]]}


def t_plan_chef_menu(ctx, budget, adults, children=0, vegetarian=False):
    try:
        _, menu = suggest_menu(ctx['user'], {'budget': budget, 'people': adults, 'children': children, 'vegetarian': vegetarian, 'distance': 50})
    except ValidationError as error:
        raise ToolError(' '.join(error.messages))
    return {'portions': servings_label(adults, children), 'chefs_page': reverse('chefs') + ('?vegetarian=any' if vegetarian else ''),
            'menu': [{'dish': item['dish'].name, 'url': reverse('dish_detail', args=[item['dish'].slug]),
                      'ingredient_estimate': _money(item['estimate'])} for item in menu],
            'note': 'Chi phí nguyên liệu ước tính = giá món × 45% × số suất, chưa gồm tiền công đầu bếp.'}


def t_suggest_dinner(ctx):
    user = _require_customer(ctx)
    result = dinner_after_lunch(user)
    if not result:
        return {'note': 'Khách chưa có đơn bữa trưa nào (đặt trong khung 10:00–14:59).'}
    return {'lunch': result['lunch_label'], 'lunch_is_today': result['today'],
            'suggestions': [{**_dish_brief(i['dish']), 'reason': i['reason']} for i in result['items']]}


def t_find_restaurants(ctx, query='', district='', open_now=False):
    items = Restaurant.objects.filter(approved=True).select_related('owner').order_by('pk')
    if query:
        items = items.filter(Q(name__icontains=query) | Q(cuisine__icontains=query))
    if district:
        items = items.filter(district__icontains=district)
    rows = []
    for r in items[:20]:
        is_open = r.is_open
        if open_now and not is_open:
            continue
        row = {'name': r.name, 'url': reverse('restaurant_detail', args=[r.slug]), 'district': r.district, 'cuisine': r.cuisine,
               'address': _clip(r.address, 120), 'open_now': is_open, 'delivery_radius_km': r.service_radius}
        if r.is_listing_only:  # real place from OpenStreetMap, not a partner: no ordering through DavidFood
            row.update(partner=False, delivery_radius_km=None, note='Quán thực tế, chưa hợp tác với DavidFood: không đặt món qua web.')
        rows.append(row)
        if len(rows) == 8:
            break
    return {'count': len(rows), 'restaurants': rows}


def t_nearby_real_places(ctx, radius_m=1500):
    loc = _location(ctx)
    if not loc:
        return {'note': 'Chưa biết vị trí khách. Mời khách bấm nút 📍 "Chia sẻ vị trí" trong khung chat (hoặc mở /ban-do-quanh-day/), '
                        'hoặc đăng nhập và thêm địa chỉ.'}
    try:
        places = nearby.real_places(loc[0], loc[1], radius_m)
    except ConnectionError:
        raise ToolError('Hiện không kết nối được máy chủ bản đồ OpenStreetMap nên chưa lấy được danh sách quán thực tế, '
                        'vui lòng thử lại sau ít phút.')
    shown = places[:10]
    # Mini map in the chat bubble. Not stored in the transcript (it carries the visitor's position).
    ctx['actions'].append({'type': 'map', 'center': [loc[0], loc[1]], 'label': loc[2], 'map_page': reverse('nearby_map'),
                           'places': [{'name': _clip(p['name'], 80), 'kind': p.get('kind', 'restaurant'), 'lat': p['lat'], 'lng': p['lng'],
                                       'distance': p['distance']} for p in shown]})
    return {'around': loc[2], 'source': 'OpenStreetMap (quán thực tế, không đặt qua DavidFood)', 'map_page': reverse('nearby_map'),
            'map_shown_to_customer': True,
            'places': [{'name': _clip(p['name'], 80), 'kind': p['kind_label'], 'cuisine': _clip(p['cuisine_label'], 60),
                        'distance_km': p['distance'], 'address': _clip(p['address'], 100)} for p in shown]}


def t_find_chefs(ctx, query='', district='', vegetarian='', max_price=None):
    chefs = Chef.objects.filter(approved=True, accepting=True, user__is_active=True, user__approval='approved').order_by('base_price', 'pk')
    if query:
        chefs = chefs.filter(Q(name__icontains=query) | Q(specialty__icontains=query))
    if district:
        chefs = chefs.filter(districts__icontains=district)
    if vegetarian in ('pure', 'capable'):
        chefs = chefs.filter(vegetarian_type=vegetarian)
    elif vegetarian == 'any':
        chefs = chefs.exclude(vegetarian_type='')
    if max_price is not None:
        chefs = chefs.filter(base_price__lte=max_price)
    labels = dict(VEGETARIAN_TYPES)
    return {'chefs': [{'name': c.name, 'url': reverse('chef_detail', args=[c.slug]), 'specialty': _clip(c.specialty, 120),
                       'vegetarian': labels.get(c.vegetarian_type), 'years': c.years, 'districts': c.districts,
                       'price_from': _money(c.base_price),
                       'packages': [{'name': p.name, 'people': f'{p.min_people}–{p.max_people} người (gồm trẻ em)',
                                     'hours': p.duration_hours, 'price': _money(p.price)} for p in c.packages.filter(active=True)[:3]]}
                      for c in chefs[:6]]}


def t_chef_offer_for_dish(ctx, dish_id, people=4):
    dish = Dish.objects.filter(pk=dish_id, restaurant__approved=True).first()
    if not dish:
        raise ToolError('Không tìm thấy món này.')
    offer = chef_offer(dish, people)
    if not offer:
        return {'note': f'Chưa có gói đầu bếp phù hợp cho {people} người' + (' nấu chay' if dish.vegetarian else '') + '.'}
    return {'dish': dish.name, 'people': offer['people'], 'order_cost': _money(offer['order_cost']),
            'chef': offer['chef'].name, 'chef_url': reverse('chef_detail', args=[offer['chef'].slug]),
            'package': offer['package'].name, 'labor': _money(offer['package'].price), 'ingredients_estimate': _money(offer['ingredients']),
            'total_estimate': _money(offer['total']), 'per_person': _money(offer['per_person']),
            'book_url': f"{reverse('book_chef', args=[offer['chef'].slug])}?package={offer['package'].pk}&people={offer['people']}&dish={dish.slug}"}


def t_list_promotions(ctx):
    now = timezone.now()
    vouchers = Voucher.objects.filter(active=True, starts_at__lte=now, ends_at__gte=now).order_by('ends_at')[:8]
    kinds = {'percent': 'giảm %', 'fixed': 'giảm tiền', 'shipping': 'miễn phí giao'}
    return {'promotions_page': reverse('promotions'), 'vouchers': [
        {'code': v.code, 'name': v.name, 'type': kinds.get(v.kind, v.kind),
         'value': f'{v.value:,.0f}%' if v.kind == 'percent' else (None if v.kind == 'shipping' else _money(v.value)),
         'max_discount': _money(v.max_discount),
         'min_order': _money(v.min_order), 'new_customer_only': v.new_customer_only,
         'ends': timezone.localtime(v.ends_at).strftime('%d/%m/%Y')} for v in vouchers]}


def t_get_store_info(ctx):
    get = SystemSetting.get_value
    return {
        'categories': [{'slug': c.slug, 'name': c.name} for c in Category.objects.order_by('name')],
        'delivery_fee': f"{_money(get('delivery_base', '15000'))} cho {get('delivery_free_km', '3')} km đầu, "
                        f"thêm {_money(get('delivery_per_km', '3000'))} mỗi km tiếp theo (khoảng cách đường chim bay).",
        'payment_methods': list(commerce.payment_methods().values()),
        'bank_transfer': 'Sau khi đặt, trang đơn hàng hiện mã VietQR (số tiền và nội dung = mã đơn). Khách chuyển khoản rồi bấm '
                         '"Tôi đã chuyển khoản"; DavidFood đối soát xong thì nhà hàng mới nhận đơn.',
        'group_order': 'Ở trang món, mở "Đặt cho nhóm" để ghi tên người ăn; giỏ hàng có nút "Đặt giống" và gợi ý cho người kế tiếp; '
                       'cả nhóm thanh toán một lần, đơn có bảng chia tiền.',
        'children_portion': f"Trẻ em dưới 12 tuổi tính {get('child_portion', '0.5')} suất người lớn khi gợi ý theo ngân sách.",
        'chef_booking': f"Đặt đầu bếp trước tối thiểu {get('booking_lead_hours', '2')} giờ; đầu bếp gửi báo giá gồm tiền công và "
                        'nguyên liệu, khách chấp nhận báo giá thì lịch mới được giữ.',
        'account': 'Cần xác thực email (liên kết gửi khi đăng ký) trước khi đặt món hoặc đặt đầu bếp.',
        'pages': {'dishes': reverse('dishes'), 'nearby_map': reverse('nearby_map'), 'chefs': reverse('chefs'),
                  'promotions': reverse('promotions'), 'cart': reverse('cart'), 'orders': reverse('orders')},
    }


def t_my_orders(ctx, code='', limit=5):
    user = _require_customer(ctx)
    orders = Order.objects.filter(customer=user).select_related('restaurant', 'payment').order_by('-created_at')
    if code:
        orders = orders.filter(code__iexact=code.strip())
    rows = [{'code': o.code, 'url': reverse('order_detail', args=[o.pk]), 'restaurant': o.restaurant.name,
             'status': o.get_status_display(), 'total': _money(o.total),
             'payment': f'{o.payment.get_method_display()} – {o.payment.get_status_display()}',
             'created': timezone.localtime(o.created_at).strftime('%d/%m/%Y %H:%M'),
             'items': [f'{i.quantity} × {i.name}' + (f' ({i.person})' if i.person else '') for i in o.items.all()[:8]]}
            for o in orders[:limit]]
    return {'orders': rows, 'note': None if rows else 'Không tìm thấy đơn hàng.'}


def t_my_cart(ctx):
    user = _require_customer(ctx)
    from apps.commerce.models import Cart
    cart = Cart.objects.filter(user=user).first()
    items = list(cart.items.select_related('dish__restaurant').order_by('pk')) if cart else []
    return {'cart_page': reverse('cart'), 'restaurant': items[0].dish.restaurant.name if items else None,
            'items': [{'dish_id': i.dish_id, 'name': i.dish.name, 'quantity': i.quantity, 'person': i.person or None,
                       'total': _money(i.total)} for i in items],
            'subtotal': _money(sum((i.total for i in items), Decimal(0)))}


def t_propose_add_to_cart(ctx, dish_id, quantity, person='', note=''):
    dish = Dish.objects.filter(pk=dish_id, restaurant__approved=True).select_related('restaurant__owner').first()
    if not dish:
        raise ToolError('Không tìm thấy món này.')
    if not dish.available or dish.stock < quantity or not dish.restaurant.is_open:
        raise ToolError('Món đang ngừng bán, không đủ số lượng hoặc nhà hàng đang đóng cửa.')
    person, note = ' '.join(person.split())[:40], ' '.join(note.split())[:120]
    ctx['actions'].append({'type': 'add_to_cart', 'dish_id': dish.pk, 'name': dish.name, 'restaurant': dish.restaurant.name,
                           'price': _money(dish.price), 'quantity': quantity, 'person': person, 'note': note,
                           'url': reverse('dish_detail', args=[dish.slug]), 'post_url': reverse('add_cart', args=[dish.pk])})
    return {'shown_to_customer': True, 'dish': dish.name, 'quantity': quantity, 'person': person or None,
            'message': 'Đã hiện nút "Thêm vào giỏ" cho khách. Món CHƯA được thêm; khách phải tự bấm nút. '
                       'Giỏ chỉ chứa món của một nhà hàng.'}


HANDLERS = {name[2:]: fn for name, fn in globals().items() if name.startswith('t_')}
assert set(HANDLERS) == set(TOOL_SCHEMAS), set(HANDLERS) ^ set(TOOL_SCHEMAS)


def run_tool(name, args, ctx):
    """Validate and execute one tool. Returns (content, is_error)."""
    try:
        validate(name, args)
        return HANDLERS[name](ctx, **args), False
    except ToolError as error:
        return {'error': str(error)}, True
    except Exception:  # never let one broken lookup kill the whole conversation
        logger.exception('Chat tool %s failed', name)
        return {'error': 'Lỗi hệ thống khi tra cứu, hãy thử cách khác hoặc xin lỗi khách.'}, True

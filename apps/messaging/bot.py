"""Auto-reply assistant that answers a customer on behalf of one restaurant or one chef.

It answers from the partner's real data (menu, prices, hours, delivery fee, the customer's orders, chef packages and
schedule) in the friendly register of a shop employee ("Dạ, …"). It says honestly that it is an automatic assistant
when asked, and it escalates to the real person (`escalate=True`) on complaints, requests for a person, or questions it
cannot answer. With ANTHROPIC_API_KEY configured, Claude rewrites the rule answer more naturally from the same facts.
"""
import logging
import re
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.core.money import vnd
from apps.intelligence.services import normalized

logger = logging.getLogger(__name__)
WEEKDAY_NAMES = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật']


@dataclass
class Reply:
    text: str
    escalate: bool = False      # tell the partner a person is needed
    reason: str = ''            # 'human', 'complaint', 'unsure'


def has(norm, *phrases):
    return any(re.search(rf'(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])', norm) for p in phrases)


HUMAN_WORDS = ('nguoi that', 'nhan vien', 'gap chu', 'chu quan', 'noi chuyen voi', 'gap nguoi', 'tu van vien', 'khong phai bot',
               'khong muon noi voi bot', 'admin', 'quan ly', 'goi dien', 'nguoi tra loi')
COMPLAINT_WORDS = ('khieu nai', 'hoan tien', 'giao cham', 'cham qua', 'lau qua', 'sai mon', 'thieu mon', 'nham mon', 'bi nguoi',
                   'nguoi het', 'bi hong', 'thiu', 'thai do', 'that vong', 'te qua', 'do qua', 'boc phot', 'lua dao', 'bi lua')


ASKING_IF_HUMAN = ('phai nguoi that', 'nguoi that khong', 'la nguoi that', 'la bot', 'phai bot', 'nguoi hay may')
STOPWORDS = {'toi', 'minh', 'ban', 'cua', 'dau', 'roi', 'khong', 'nay', 'gio', 'bao', 'nhieu', 'cho', 'voi', 'mon', 'quan', 'anh',
             'chi', 'the', 'nao', 'duoc', 'can', 'muon', 'hoi', 'gia', 'hom', 'mai', 'nhe', 'nha', 'oi', 'van', 'con', 'het', 'lam',
             'tien', 'phan', 'suat', 'dat', 'giao', 'ship', 'don', 'hang', 'nguoi', 'them', 'cai', 'nhung', 'gi', 'sao', 'vay'}
ORDER_WORDS = ('don hang', 'ma don', 'don cua', 'don minh', 'don toi', 'toi dau', 'den dau', 'bao gio toi', 'chua toi', 'chua nhan duoc',
               'dang o dau', 'giao chua', 'xong chua', 'tinh trang don', 'trang thai don', 'kiem tra don')


def wants_human(text):
    norm = normalized(text)
    return has(norm, *HUMAN_WORDS) and not has(norm, *ASKING_IF_HUMAN)


def _greeting(thread, norm):
    if re.fullmatch(r'\s*(xin chao|chao|hello|hi|alo|hey|chao ban|chao shop|chao quan|chao em|chao anh|chao chi|e oi|em oi|shop oi|quan oi|ad oi)\W*\s*', norm):
        if thread.restaurant_id:
            return (f'Dạ {thread.partner_name} xin chào anh/chị ạ 👋 Anh/chị muốn xem thực đơn, hỏi giá món, giờ mở cửa '
                    'hay kiểm tra đơn hàng ạ?')
        return (f'Dạ em chào anh/chị ạ 👋 Đây là trợ lý của đầu bếp {thread.partner_name}. Anh/chị cần hỏi gói nấu, giá, '
                'lịch trống hay thực đơn ạ?')
    return None


def _common(thread, norm):
    if has(norm, 'ban la ai', 'em la ai', 'bot', 'tu dong', 'may tra loi', 'robot', 'ai tra loi', 'nguoi that khong', 'co phai nguoi'):
        return Reply(f'Dạ em là trợ lý trả lời tự động của {thread.partner_name}, em trả lời nhanh theo dữ liệu của '
                     f'{thread.partner_kind} ạ. Nếu anh/chị muốn nói chuyện trực tiếp, anh/chị bấm nút “Gặp người thật” '
                     'phía trên, em sẽ báo ngay ạ.')
    if has(norm, 'cam on', 'thanks', 'thank', 'tks', 'ok em', 'oke', 'ok nhe', 'duoc roi'):
        return Reply('Dạ không có gì ạ, anh/chị cần gì cứ nhắn em nhé 😊')
    if has(norm, 'tam biet', 'bye', 'hen gap lai'):
        return Reply('Dạ em chào anh/chị, chúc anh/chị một ngày ngon miệng ạ! 🍲')
    return None


# ------------------------------------------------------------------ restaurant
def _dish_hits(restaurant, norm):
    dishes = list(restaurant.dishes.select_related('category'))
    exact = [d for d in dishes if normalized(d.name) in norm]
    if exact:
        return sorted(exact, key=lambda d: -len(d.name))[:3]
    words = {w for w in re.findall(r'[a-z0-9]+', norm) if len(w) >= 3 and w not in STOPWORDS}
    scored = []
    for d in dishes:
        name = normalized(d.name).split()
        score = sum(1 for w in words if w in name)
        if score >= 2 or (score == 1 and len(name) == 1):
            scored.append((score, d))
    return [d for _, d in sorted(scored, key=lambda x: -x[0])[:3]]


def _dish_line(d):
    line = f'• {d.name}: {vnd(d.price)}'
    if d.original_price and d.original_price > d.price:
        line += f' (giá gốc {vnd(d.original_price)})'
    if not d.available or not d.stock:
        line += ' – hôm nay tạm hết'
    return line


def _today_hours(restaurant):
    now = timezone.localtime()
    hour = restaurant.opening_hours.filter(weekday=now.weekday()).first()
    if not hour:
        return 'hôm nay quán nghỉ ạ.'
    span = 'mở cả ngày' if hour.opens.hour == 0 and hour.closes.hour == 23 else f'mở từ {hour.opens:%H:%M} đến {hour.closes:%H:%M}'
    state = 'quán đang nhận đơn' if restaurant.is_open else 'hiện quán chưa nhận đơn'
    return f'hôm nay ({WEEKDAY_NAMES[now.weekday()]}) quán {span}, {state} ạ.'


def _dish_elsewhere(restaurant, norm):
    """A dish the customer names that this restaurant does not sell (so the answer is a clear "no")."""
    from apps.catalog.models import Dish
    names = {}
    for d in Dish.objects.exclude(restaurant=restaurant).select_related('category').only('name', 'category'):
        names.setdefault(normalized(d.name), d)
    found = [d for key, d in names.items() if key in norm]
    if found:
        return max(found, key=lambda d: len(d.name))
    generic = {'pho': 'phở', 'bun cha': 'bún chả', 'bun bo': 'bún bò', 'banh mi': 'bánh mì', 'lau': 'lẩu', 'pizza': 'pizza', 'sushi': 'sushi',
               'tra sua': 'trà sữa', 'ga ran': 'gà rán', 'banh cuon': 'bánh cuốn'}
    for key, label in generic.items():
        if has(norm, key) and not restaurant.dishes.filter(name__icontains=label).exists():
            return type('Missing', (), {'name': label, 'category': None})()
    return None


def _order_status(thread, r):
    from apps.commerce.models import Order
    orders = list(Order.objects.filter(customer=thread.customer, restaurant=r).order_by('-created_at')[:2])
    if not orders:
        return Reply('Dạ em chưa thấy đơn nào của anh/chị ở quán ạ. Anh/chị kiểm tra giúp em mục “Đơn hàng của tôi” nhé.')
    o = orders[0]
    when = timezone.localtime(o.created_at).strftime('%H:%M %d/%m')
    text = f'Dạ đơn {o.code} (đặt lúc {when}, {vnd(o.total)}) đang ở trạng thái “{o.get_status_display()}” ạ. Chi tiết: /don-hang/{o.pk}/'
    if o.status in ('pending', 'accepted', 'preparing'):
        text += '\nQuán đang xử lý, có cập nhật là anh/chị nhận được thông báo ngay ạ.'
    return Reply(text)


def restaurant_reply(thread, text):
    from apps.commerce.models import Voucher
    from apps.core.models import SystemSetting
    r, norm = thread.restaurant, normalized(text)
    if has(norm, *ORDER_WORDS) or re.search(r'\b(df|fh)[0-9a-f]{6,12}\b', norm):
        return _order_status(thread, r)
    dishes = _dish_hits(r, norm)
    if not dishes:
        missing = _dish_elsewhere(r, norm)
        if missing:
            similar = list(r.dishes.filter(available=True, category=missing.category)[:3]) or list(r.dishes.filter(available=True)[:3])
            text = f'Dạ quán mình chưa có món {missing.name.lower()} ạ.'
            if similar:
                text += ' Anh/chị tham khảo mấy món của quán nhé:\n' + '\n'.join(_dish_line(d) for d in similar)
            return Reply(text)

    if dishes and has(norm, 'thanh phan', 'nguyen lieu', 'di ung', 'co hanh', 'co tom', 'co lac', 'co dau phong', 'lam tu', 'gom nhung gi', 'co gi trong'):
        d = dishes[0]
        parts = [f'Dạ món {d.name} gồm: {d.ingredients or "quán chưa khai báo đầy đủ thành phần"}.']
        if d.allergens:
            parts.append(f'Lưu ý dị ứng: {d.allergens}.')
        parts.append('Nếu anh/chị bị dị ứng nặng, anh/chị ghi chú khi đặt hoặc bấm “Gặp người thật” để quán xác nhận lại giúp nhé.')
        return Reply(' '.join(parts))
    if dishes:
        lines = '\n'.join(_dish_line(d) for d in dishes)
        d = dishes[0]
        extra = f'\nMón {d.name} chuẩn bị khoảng {d.prep_minutes} phút. Anh/chị đặt ở đây ạ: /mon-an/{d.slug}/'
        return Reply(f'Dạ quán có ạ:\n{lines}{extra}')
    if has(norm, 'gio mo cua', 'may gio', 'mo cua', 'dong cua', 'con mo', 'mo khong', 'con ban', 'con nhan don', 'nghi khong', 'gio lam'):
        return Reply('Dạ ' + _today_hours(r))
    if has(norm, 'dia chi', 'o dau', 'cho nao', 'duong nao', 'so dien thoai', 'sdt', 'hotline', 'lien he'):
        return Reply(f'Dạ quán ở {r.address}, {r.district}, Hà Nội. Số điện thoại của quán: {r.phone} ạ.')
    if has(norm, 'ship', 'giao hang', 'phi giao', 'tien ship', 'giao toi', 'giao den', 'bao lau', 'mat bao lau', 'giao xa', 'freeship'):
        base = vnd(SystemSetting.get_value('delivery_base', '15000'))
        free_km = SystemSetting.get_value('delivery_free_km', '3')
        per_km = vnd(SystemSetting.get_value('delivery_per_km', '3000'))
        return Reply(f'Dạ phí giao là {base} cho {free_km} km đầu, sau đó {per_km} mỗi km ạ. Quán giao trong bán kính '
                     f'{r.service_radius} km; món thường được chuẩn bị trong 15–30 phút, rồi shipper giao tới anh/chị. '
                     'Phí chính xác hiện ngay ở trang thanh toán khi anh/chị chọn địa chỉ ạ.')
    if has(norm, 'khuyen mai', 'giam gia', 'voucher', 'ma giam', 'uu dai', 'sale', 'coupon'):
        now = timezone.now()
        vouchers = list(Voucher.objects.filter(active=True, starts_at__lte=now, ends_at__gte=now).filter(
            restaurant__in=[r]).order_by('-value')[:2]) + list(Voucher.objects.filter(
            active=True, starts_at__lte=now, ends_at__gte=now, restaurant__isnull=True).order_by('-value')[:3])
        if not vouchers:
            return Reply('Dạ hiện chưa có mã giảm giá nào đang chạy ạ, có ưu đãi mới em báo anh/chị liền nhé.')
        lines = '\n'.join(f'• {v.code}: {v.name}' + (f' (đơn từ {vnd(v.min_order)})' if v.min_order else '') for v in vouchers[:4])
        return Reply(f'Dạ hiện có các mã này ạ:\n{lines}\nAnh/chị nhập mã ở bước thanh toán là được giảm ngay ạ.')
    if has(norm, 'thanh toan', 'chuyen khoan', 'tien mat', 'cod', 'qr', 'the ngan hang', 'momo', 'vi dien tu'):
        return Reply('Dạ anh/chị có thể trả tiền mặt khi nhận hàng, hoặc chuyển khoản bằng mã VietQR hiện ngay ở trang thanh toán '
                     '(mọi ngân hàng đều quét được) ạ.')
    if has(norm, 'dat ban', 'giu ban', 'an tai quan', 'cho ngoi'):
        return Reply('Dạ trên DavidFood quán nhận đặt món giao tận nơi, chưa nhận đặt bàn qua đây ạ. Anh/chị muốn hỏi thêm '
                     'thì bấm “Gặp người thật”, quán trả lời trực tiếp nhé.')
    if has(norm, 'chay'):
        veg = list(r.dishes.filter(vegetarian=True, available=True)[:5])
        if not veg:
            return Reply('Dạ hiện quán chưa có món chay ạ, em xin lỗi anh/chị nhé.')
        return Reply('Dạ món chay của quán có ạ:\n' + '\n'.join(_dish_line(d) for d in veg))
    if has(norm, 'thuc don', 'menu', 'mon gi', 'co mon', 'mon nao', 'ban gi', 'goi y', 'ngon nhat', 'ban chay', 'dac san',
           'nen an', 'an gi', 'mon ngon', 'best seller', 're nhat', 'gia', 'bao nhieu'):
        cheap = has(norm, 're nhat', 're', 'tiet kiem')
        qs = r.dishes.filter(available=True, stock__gt=0).order_by('price' if cheap else '-original_price', 'name')
        top = list(qs[:5])
        if not top:
            return Reply('Dạ hôm nay quán tạm hết món rồi ạ, anh/chị quay lại sau giúp em nhé.')
        intro = 'Dạ mấy món giá dễ chịu của quán ạ:' if cheap else 'Dạ mấy món được gọi nhiều ở quán ạ:'
        return Reply(f'{intro}\n' + '\n'.join(_dish_line(d) for d in top) + f'\nThực đơn đầy đủ ở trang quán: /nha-hang/{r.slug}/')
    return None


# ------------------------------------------------------------------ chef
def _date_in(norm):
    today = timezone.localdate()
    if has(norm, 'hom nay', 'toi nay', 'trua nay', 'chieu nay'):
        return today
    if has(norm, 'ngay kia', 'ngay mot'):
        return today + timedelta(days=2)
    if has(norm, 'mai', 'ngay mai'):
        return today + timedelta(days=1)
    m = re.search(r'(?<!\d)(\d{1,2})\s*[/-]\s*(\d{1,2})(?:\s*[/-]\s*(\d{2,4}))?(?!\d)', norm)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        year = int(m.group(3)) if m.group(3) else today.year
        year += 2000 if year < 100 else 0
        try:
            value = today.replace(year=year, month=month, day=day)
        except ValueError:
            return None
        return value if m.group(3) or value >= today else value.replace(year=year + 1)
    names = {'thu 2': 0, 'thu hai': 0, 'thu 3': 1, 'thu ba': 1, 'thu 4': 2, 'thu tu': 2, 'thu 5': 3, 'thu nam': 3,
             'thu 6': 4, 'thu sau': 4, 'thu 7': 5, 'thu bay': 5, 'chu nhat': 6, 'cn': 6}
    for name, weekday in names.items():
        if has(norm, name):
            return today + timedelta(days=(weekday - today.weekday()) % 7)
    return None


def _day_schedule(chef, day):
    from apps.chefs import services
    label = f'{WEEKDAY_NAMES[day.weekday()]} {day:%d/%m}'
    if chef.days_off.filter(date=day).exists():
        return f'Dạ {label} đầu bếp nghỉ ạ, anh/chị chọn giúp em ngày khác nhé.'
    hours = chef.availability.filter(weekday=day.weekday()).first()
    if not hours:
        return f'Dạ {label} không nằm trong lịch làm việc của đầu bếp ạ.'
    busy = services.busy_slots(chef, day)
    text = f'Dạ {label} đầu bếp nhận lịch từ {hours.starts:%H:%M} đến {hours.ends:%H:%M}'
    if busy:
        text += ', đã kín các khung ' + ', '.join(f'{a:%H:%M}–{b:%H:%M}' for a, b in busy) + '; các giờ còn lại anh/chị đặt được ạ.'
    else:
        text += ', hiện còn trống cả ngày ạ.'
    return text + f' Anh/chị đặt lịch ở đây, hệ thống báo ngay nếu giờ đó đã kín: /dat-dau-bep/{chef.slug}/'


def chef_reply(thread, text):
    from apps.chefs.models import Booking
    chef, norm = thread.chef, normalized(text)
    day = _date_in(norm)
    if day and has(norm, 'lich', 'ranh', 'trong', 'ban', 'nhan', 'dat', 'duoc khong', 'co the', 'nau', 'den', 'gio') or day and len(norm.split()) <= 4:
        return Reply(_day_schedule(chef, day))
    if has(norm, 'lich dat', 'bao gia', 'yeu cau', 'don dat', 'ma lich', 'xac nhan chua', 'gui bao gia'):
        bookings = list(Booking.objects.filter(customer=thread.customer, chef=chef).order_by('-created_at')[:2])
        if not bookings:
            return Reply(f'Dạ em chưa thấy lịch đặt nào của anh/chị với đầu bếp ạ. Anh/chị gửi yêu cầu ở đây nhé: /dat-dau-bep/{chef.slug}/')
        b = bookings[0]
        start = timezone.localtime(b.starts_at).strftime('%H:%M %d/%m')
        text = f'Dạ lịch {b.code} lúc {start} đang “{b.get_status_display()}” ạ'
        text += f', báo giá hiện tại {vnd(b.total)}.' if b.total else ', đầu bếp sẽ gửi báo giá sớm ạ.'
        return Reply(text + f' Chi tiết: /lich-dat/{b.pk}/')
    if has(norm, 'gia', 'bao nhieu', 'chi phi', 'goi', 'combo', 'tien cong', 'phi'):
        packages = list(chef.packages.filter(active=True).order_by('price'))
        if not packages:
            return Reply('Dạ đầu bếp đang cập nhật gói dịch vụ ạ, anh/chị bấm “Gặp người thật” để hỏi trực tiếp nhé.', True, 'unsure')
        lines = '\n'.join(f'• {p.name}: {vnd(p.price)} tiền công, {p.min_people}–{p.max_people} người, khoảng {p.duration_hours} giờ'
                          for p in packages)
        return Reply(f'Dạ các gói của đầu bếp {chef.name} ạ:\n{lines}\nTiền nguyên liệu báo riêng trong báo giá, tùy thực đơn anh/chị chọn ạ.')
    if has(norm, 'lich', 'ranh', 'trong lich', 'ngay nao', 'khi nao', 'gio lam', 'lam viec', 'nghi'):
        hours = list(chef.availability.order_by('weekday'))
        week = '; '.join(f'{WEEKDAY_NAMES[h.weekday]} {h.starts:%H:%M}–{h.ends:%H:%M}' for h in hours) or 'chưa cập nhật'
        offs = list(chef.days_off.filter(date__gte=timezone.localdate()).order_by('date')[:3])
        text = f'Dạ lịch làm việc của đầu bếp: {week}.'
        if offs:
            text += ' Sắp tới nghỉ các ngày ' + ', '.join(f'{o.date:%d/%m}' for o in offs) + '.'
        return Reply(text + ' Anh/chị nhắn ngày cụ thể (ví dụ “thứ 7” hoặc “12/12”), em xem giờ trống giúp ạ.')
    if has(norm, 'khu vuc', 'quan nao', 'co den', 'phuc vu o', 'xa khong', 'phuong'):
        return Reply(f'Dạ đầu bếp phục vụ các khu vực: {chef.districts} ạ.')
    if has(norm, 'nguyen lieu', 'di cho', 'mua do', 'tu chuan bi'):
        return Reply('Dạ khi đặt lịch anh/chị chọn “Đầu bếp mua nguyên liệu” hoặc tự chuẩn bị ạ. Nếu đầu bếp đi chợ, tiền nguyên '
                     'liệu ghi riêng trong báo giá để anh/chị xem trước khi xác nhận ạ.')
    if has(norm, 'chay'):
        return Reply(f'Dạ {chef.vegetarian_hint}' if chef.vegetarian_hint else 'Dạ đầu bếp chuyên món mặn, anh/chị cần thực đơn chay thì '
                     'ghi rõ trong yêu cầu, đầu bếp sẽ báo lại có nhận được không ạ.')
    if has(norm, 'nau mon', 'mon gi', 'chuyen', 'thuc don', 'menu', 'so truong', 'kinh nghiem', 'nau ngon'):
        signature = ', '.join(d.name for d in chef.signature_dishes.all()[:4])
        text = f'Dạ đầu bếp {chef.name} chuyên {chef.specialty}, {chef.years} năm kinh nghiệm ạ.'
        if signature:
            text += f' Món sở trường: {signature}.'
        return Reply(text + ' Anh/chị gửi thực đơn mong muốn khi đặt lịch, đầu bếp sẽ báo giá theo đúng thực đơn đó ạ.')
    if has(norm, 'dat lich', 'thue', 'book', 'dat dau bep', 'lam sao dat', 'cach dat'):
        return Reply(f'Dạ anh/chị đặt ở đây ạ: /dat-dau-bep/{chef.slug}/ – chọn gói, ngày giờ, số người, địa chỉ. Đầu bếp gửi '
                     'báo giá chi tiết, anh/chị đồng ý thì lịch mới được chốt ạ.')
    return None


# ------------------------------------------------------------------ entry point
def rule_reply(thread, text):
    norm = normalized(text)
    if has(norm, *COMPLAINT_WORDS):
        return Reply(f'Dạ em rất xin lỗi anh/chị vì trải nghiệm chưa tốt ạ 🙏 Em đã báo ngay cho {thread.partner_name}, '
                     f'{thread.partner_kind} sẽ trực tiếp trả lời anh/chị trong ít phút nữa ạ.', True, 'complaint')
    greeting = _greeting(thread, norm)
    if greeting:
        return Reply(greeting)
    found = (restaurant_reply if thread.restaurant_id else chef_reply)(thread, text) or _common(thread, norm)
    if found:
        return found
    return Reply(f'Dạ câu này em chưa trả lời chắc chắn được ạ. Em đã chuyển tin nhắn tới {thread.partner_name}, '
                 f'{thread.partner_kind} sẽ trả lời anh/chị sớm nhất có thể nhé.', True, 'unsure')


def _polish(thread, text, draft):
    """Claude rewrites the rule answer more naturally, using only its facts. Any problem -> the rule answer stays."""
    try:
        from apps.intelligence.chat import get_client
        history = [f'{"Khách" if m.kind == "customer" else "Quán"}: {m.body}' for m in thread.messages.order_by('-pk')[:6]][::-1]
        prompt = (f'Bạn là trợ lý trả lời tự động của {thread.partner_kind} "{thread.partner_name}" trên DavidFood. Viết lại câu trả lời '
                  'dưới đây bằng tiếng Việt thân thiện, xưng "em", gọi khách là "anh/chị", tối đa 4 câu. Chỉ dùng dữ kiện có trong câu '
                  'trả lời gốc, giữ nguyên mọi giá tiền, giờ, mã và đường dẫn bắt đầu bằng /. Không hứa điều không có trong dữ kiện. '
                  'Nếu khách hỏi bạn có phải người thật không, nói rõ bạn là trợ lý tự động.\n\n'
                  'Hội thoại gần đây:\n' + '\n'.join(history) + f'\n\nTin nhắn mới của khách: {text}\n\nCâu trả lời gốc:\n{draft}')
        response = get_client().messages.create(model=settings.CHAT_MODEL, max_tokens=600,
                                                messages=[{'role': 'user', 'content': prompt}])
        polished = ''.join(block.text for block in response.content if getattr(block, 'type', '') == 'text').strip()
        return polished[:1000] or draft
    except Exception:  # network, quota, safety refusal: the rule answer is always good enough
        logger.warning('Không viết lại được câu trả lời tự động', exc_info=True)
        return draft


def reply(thread, text):
    answer = rule_reply(thread, text)
    if settings.CHAT_AI:
        answer.text = _polish(thread, text, answer.text)
    return answer

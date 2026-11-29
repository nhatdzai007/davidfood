"""Free consultant mode (no AI, no API key): understands common Vietnamese requests with rules and answers from the
same live-data tools as the Claude mode, so prices, stock and links are identical."""
import re


from apps.catalog.models import Category, Dish, Restaurant
from .chat_tools import run_tool
from .services import normalized
from apps.core.money import vnd as vnd_text

NUMBER_WORDS = {'mot': 1, 'hai': 2, 'ba': 3, 'bon': 4, 'tu': 4, 'nam': 5, 'sau': 6, 'bay': 7, 'tam': 8, 'chin': 9, 'muoi': 10}
STOPWORDS = set('''toi minh ban em anh chi ad shop oi nhe nha a ah ha da vang muon an uong mon do gi co khong ko k nao cho voi la va can tim
goi y giup xem hay thi de o the nhung cac nhieu it vai hom nay ngon re gia duoi tren khoang tam nguoi dat mua lay mot hai ba bon nam sau bay tam
chin muoi nghin ngan trieu tr dong d vnd lon tre be em con chau dua nho phan suat gium dum duoc ma thu luon gio sang trua toi chieu bua nua'''.split())
WELCOME_MENU = ('Mình có thể giúp bạn:\n'
                '- Tìm món theo tên, giá, món chay – VD *"phở dưới 60k"*, *"món chay"*\n'
                '- Gợi ý theo số người và ngân sách – VD *"2 người lớn 1 bé, 300 nghìn"*\n'
                '- *"Tối nay ăn gì?"*, khuyến mãi, thuê đầu bếp, quán quanh đây\n'
                '- Tra **đơn hàng** và **giỏ hàng** của bạn')


# ------------------------------------------------------------------ entity extraction
def _num(text):
    return float(text.replace(',', '.'))


def parse_money(norm):
    """Amounts written as 50k, 50 nghìn, 1tr5, 1.5 triệu, 300.000đ, 300,000 … -> list of ints (đồng)."""
    found = []
    for m in re.finditer(r'(\d+(?:[.,]\d+)?)\s*(k|nghin|ngan|n)(?![a-z])', norm):
        found.append(int(_num(m.group(1)) * 1000))
    for m in re.finditer(r'(\d+(?:[.,]\d+)?)\s*(tr|trieu|cu|m)(\d)?(?![a-z])', norm):
        value = _num(m.group(1)) + (int(m.group(3)) / 10 if m.group(3) else 0)
        found.append(int(value * 1_000_000))
    for m in re.finditer(r'(?<![\d.,])(\d{1,3}(?:[.,]\d{3})+|\d{4,})(?![\d.,]*\s*(?:k|nghin|ngan|tr|trieu))', norm):
        value = int(re.sub(r'[.,]', '', m.group(1)))
        if value >= 1000:
            found.append(value)
    return found


def parse_people(norm):
    text = ' ' + norm + ' '
    for word, value in NUMBER_WORDS.items():
        text = re.sub(rf'(?<![a-z]){word}(?=\s+(?:nguoi|tre|be|chau|dua|nl|suat|phan))', str(value), text)
    adults = re.search(r'(\d+)\s*(?:nguoi lon|nl\b)', text)
    children = re.search(r'(\d+)\s*(?:tre em|tre nho|tre|be|chau|dua nho|dua)(?![a-z])', text)
    total = re.search(r'(\d+)\s*(?:nguoi|suat)(?! lon)', text)
    a = int(adults.group(1)) if adults else (int(total.group(1)) if total else 0)
    c = int(children.group(1)) if children else 0
    if total and not adults and children:  # "5 người trong đó 2 bé" -> 3 adults
        a = max(1, a - c) if a > c else a
    return min(a, 100), min(c, 50)


def parse_quantity(norm):
    m = re.search(r'(\d+)\s*(?:phan|suat|to|dia|ly|hop|cai|chen)(?![a-z])', norm)
    return max(1, min(int(m.group(1)), 20)) if m else 1


def _has(norm, *words):
    return any(re.search(rf'(?<![a-z]){re.escape(w)}(?![a-z])', norm) for w in words)


def find_category(norm):
    for c in sorted(Category.objects.all(), key=lambda c: -len(c.name)):
        if _has(norm, normalized(c.name)):
            return c
    return None


def find_district(norm):
    districts = sorted(set(Restaurant.objects.filter(approved=True).values_list('district', flat=True)), key=len, reverse=True)
    return next((d for d in districts if _has(norm, normalized(d))), None)


def find_dish(norm):
    best = None
    for dish in Dish.objects.filter(restaurant__approved=True, available=True).only('pk', 'name'):
        name = normalized(dish.name)
        if len(name) >= 3 and _has(norm, name) and (best is None or len(name) > len(best[1])):
            best = (dish, name)
    return best[0] if best else None


def keywords(norm):
    words = [w for w in re.findall(r'[a-z]+', norm) if w not in STOPWORDS and len(w) >= 2]
    return words


# ------------------------------------------------------------------ answer formatting
def _dish_lines(dishes, reasons=False):
    lines = []
    for d in dishes[:5]:
        extra = [d['restaurant']]
        if d.get('vegetarian'):
            extra.append('chay')
        if reasons and d.get('reasons'):
            extra.append(d['reasons'][0])
        lines.append(f"- [{d['name']}]({d['url']}) – **{d['price']}** · " + ' · '.join(extra))
    return '\n'.join(lines)


def _login_needed():
    return 'Bạn [đăng nhập](/tai-khoan/dang-nhap/) bằng tài khoản khách hàng để mình xem được thông tin này nhé.'


# ------------------------------------------------------------------ intents
def answer(user, text, location=None):
    """Returns (markdown_text, actions). `location` is the browser GPS shared with this message, if any."""
    norm = normalized(text)
    ctx = {'user': user, 'actions': [], 'location': location}

    def tool(name, **args):
        args = {k: v for k, v in args.items() if v not in (None, '', False)}
        result, is_error = run_tool(name, args, ctx)
        return None if is_error else result, (result.get('error') if is_error else None)

    money = parse_money(norm)
    adults, children = parse_people(norm)
    vegetarian = _has(norm, 'chay')
    meal = next((m for m in ('sang', 'trua', 'toi') if _has(norm, f'bua {m}', f'an {m}', f'{m} nay')), '')
    meal = {'sang': 'sáng', 'trua': 'trưa', 'toi': 'tối'}.get(meal, '')
    code = re.search(r'\b(?:df|fh)[0-9a-f]{6,12}\b', norm)  # DF… orders; FH… from before the rename

    # small talk
    if re.fullmatch(r'\s*(xin chao|chao|hello|hi|alo|hey|chao ban|chao shop|chao ad)\W*', norm):
        return 'Chào bạn 👋 ' + WELCOME_MENU, []
    if _has(norm, 'cam on', 'thanks', 'thank you', 'tks'):
        return 'Không có gì ạ! Cần chọn món hay đặt đầu bếp thì bạn cứ nhắn mình nhé 😊', []
    if _has(norm, 'gap nguoi', 'nhan vien', 'tong dai', 'hotline', 'khieu nai'):
        return ('Bạn có thể gửi yêu cầu hỗ trợ tại [Hỗ trợ & khiếu nại](/khieu-nai/) – DavidFood sẽ phản hồi sớm nhất. '
                'Với đơn hàng cụ thể, mở đơn trong [Đơn hàng của tôi](/don-hang-cua-toi/) rồi chọn "Cần hỗ trợ đơn hàng?".'), []

    # account-bound
    if code or _has(norm, 'don hang', 'don cua', 'don toi', 'don minh', 'theo doi don', 'trang thai don', 'don da dat'):
        result, error = tool('my_orders', code=code.group(0).upper() if code else '', limit=3)
        if error:
            return _login_needed(), []
        if not result['orders']:
            return 'Mình chưa thấy đơn hàng nào' + (f' có mã {code.group(0).upper()}' if code else '') + ' trong tài khoản của bạn.', []
        rows = [f"- [{o['code']}]({o['url']}) · {o['restaurant']} · **{o['status']}** · {o['total']} · {o['payment']}" for o in result['orders']]
        return 'Đơn hàng gần đây của bạn:\n' + '\n'.join(rows), []
    if _has(norm, 'gio hang', 'gio cua', 'trong gio'):
        result, error = tool('my_cart')
        if error:
            return _login_needed(), []
        if not result['items']:
            return 'Giỏ hàng của bạn đang trống. Bạn muốn mình gợi ý vài món không?', []
        rows = [f"- {i['quantity']} × {i['name']}" + (f" ({i['person']})" if i['person'] else '') + f" – {i['total']}" for i in result['items']]
        return f"Giỏ hàng ({result['restaurant']}):\n" + '\n'.join(rows) + f"\n\nTạm tính **{result['subtotal']}** – [mở giỏ hàng]({result['cart_page']}).", []

    # store information
    info = None
    if _has(norm, 'khuyen mai', 'giam gia', 'ma giam', 'voucher', 'uu dai', 'coupon', 'ma code'):
        result, _ = tool('list_promotions')
        if not result['vouchers']:
            return 'Hiện chưa có mã giảm giá nào đang áp dụng. Bạn ghé [trang khuyến mãi](/khuyen-mai/) sau nhé!', []
        rows = [f"- **{v['code']}** – {v['name']} ({v['type']}{' ' + v['value'] if v['value'] else ''}, đơn từ {v['min_order']}, "
                f"hết hạn {v['ends']})" for v in result['vouchers']]
        return 'Mã đang có hiệu lực:\n' + '\n'.join(rows) + '\n\nNhập mã ở bước thanh toán nhé.', []
    if _has(norm, 'thanh toan', 'chuyen khoan', 'qr', 'vietqr', 'cod', 'tra tien', 'phi giao', 'phi ship', 'ship', 'giao hang', 'giao den'):
        info, _ = tool('get_store_info')
        parts = []
        if _has(norm, 'phi giao', 'phi ship', 'ship', 'giao hang', 'giao den'):
            parts.append('**Phí giao:** ' + info['delivery_fee'])
        if _has(norm, 'thanh toan', 'chuyen khoan', 'qr', 'vietqr', 'cod', 'tra tien') or not parts:
            parts.append('**Thanh toán:** ' + ', '.join(info['payment_methods']) + '.')
            parts.append(info['bank_transfer'])
        return '\n\n'.join(parts), []
    if _has(norm, 'dat nhom', 'nhieu nguoi', 'ca nhom', 'ca team', 'chia tien', 'dat chung', 'dat ho') and not money:
        info, _ = tool('get_store_info')
        return '**Đặt cho nhóm:** ' + info['group_order'] + ' Nếu bạn cho mình biết số người và ngân sách, mình gợi ý món luôn nhé!', []
    if _has(norm, 'xac thuc', 'email', 'dang ky', 'mat khau', 'tai khoan', 'dang nhap'):
        info, _ = tool('get_store_info')
        return (info['account'] + ' Quên mật khẩu thì dùng [Quên mật khẩu](/tai-khoan/quen-mat-khau/); '
                'đăng ký tại [đây](/tai-khoan/dang-ky/).'), []

    # chefs
    if _has(norm, 'dau bep', 'chef', 'nau tai nha', 'nau tai gia', 'thue nguoi nau', 'co chay', 'nau co'):
        pure = _has(norm, 'den', 'chua', 'co chay', 'thuan chay', 'ram')
        district = find_district(norm)
        result, _ = tool('find_chefs', vegetarian='pure' if pure else ('any' if vegetarian else ''), district=district or '',
                         max_price=money[0] if money and not adults else None)
        if not result['chefs']:
            return 'Hiện chưa có đầu bếp phù hợp tiêu chí này. Bạn xem toàn bộ tại [Thuê đầu bếp](/dau-bep/) nhé.', []
        rows = [f"- [{c['name']}]({c['url']}) – {c['specialty']}" + (f" · {c['vegetarian']}" if c['vegetarian'] else '') +
                f" · từ **{c['price_from']}**" for c in result['chefs'][:4]]
        reply = 'Một vài đầu bếp phù hợp:\n' + '\n'.join(rows)
        if adults:
            plan, _ = tool('plan_chef_menu', budget=money[0] if money else 300000 * adults, adults=adults, children=children, vegetarian=vegetarian)
            if plan and plan['menu']:
                reply += f"\n\nThực đơn gợi ý cho {plan['portions']}:\n" + '\n'.join(
                    f"- [{m['dish']}]({m['url']}) – nguyên liệu ~{m['ingredient_estimate']}" for m in plan['menu'][:5])
        return reply + '\n\nBấm vào đầu bếp để chọn gói và đặt lịch (đặt trước tối thiểu 2 giờ).', []

    # nearby real places
    if _has(norm, 'gan day', 'quanh day', 'gan toi', 'gan minh', 'gan nha', 'xung quanh', 'ban do'):
        result, error = tool('nearby_real_places')
        if error:  # the map servers are down: say so instead of asking for the location again
            return f'{error} Bạn vẫn có thể xem [món DavidFood giao tận nơi](/mon-an/).', []
        if not result or 'places' not in result:
            return ('Bạn bấm nút 📍 **Chia sẻ vị trí** cạnh ô nhập rồi hỏi lại, hoặc mở [bản đồ Quanh đây](/ban-do-quanh-day/) '
                    'để mình tìm các quán thực tế gần bạn nhé.'), []
        if not result['places']:
            return 'Quanh bạn chưa có quán nào trên OpenStreetMap. Bạn thử mở [bản đồ](/ban-do-quanh-day/) và tăng bán kính nhé.', []
        rows = [f"- {p['name']} ({p['kind']}) – {p['distance_km']} km" for p in result['places'][:6]]
        return (f"Quán thực tế quanh {result['around']}:\n" + '\n'.join(rows) + '\n\nXem đầy đủ trên [bản đồ](/ban-do-quanh-day/).',
                ctx['actions'])

    # dinner after lunch
    if _has(norm, 'toi nay an gi', 'toi an gi', 'an toi gi', 'bua toi an gi') and user.is_authenticated:
        result, _ = tool('suggest_dinner')
        if result and result.get('suggestions'):
            return (f"Trưa {'nay' if result['lunch_is_today'] else 'gần nhất'} bạn ăn {result['lunch']}, tối thử nhé:\n" +
                    '\n'.join(f"- [{d['name']}]({d['url']}) – **{d['price']}** · {d['reason']}" for d in result['suggestions'])), []

    # a specific dish: details or add to cart
    dish = find_dish(norm)
    if dish and _has(norm, 'thanh phan', 'di ung', 'nguyen lieu', 'co gi', 'calo', 'topping', 'chi tiet'):
        d, _ = tool('get_dish_details', dish_id=dish.pk)
        options = ', '.join(f"{o['name']} (+{o['price']})" for o in d['options']) or 'không có'
        warning = '' if d['ingredients_complete'] else '\n\n⚠️ Nhà hàng chưa khai báo đầy đủ thành phần, bạn xác nhận lại với nhà hàng nếu bị dị ứng nhé.'
        return (f"**[{d['name']}]({d['url']})** – {d['price']} · {d['restaurant']}\n"
                f"- Thành phần: {d['ingredients']}\n- Dị ứng đã khai báo: {d['allergens']}\n"
                f"- Calo ước tính: {d['calories'] or 'chưa có'} · Chuẩn bị ~{d['prep_minutes']} phút\n- Topping: {options}" + warning), []
    if dish and _has(norm, 'dat', 'mua', 'them', 'lay', 'cho minh', 'cho toi', 'order'):
        person = re.search(r'(?:cho|phan cua)\s+(nguoi\s*\d+)', norm)
        result, error = tool('propose_add_to_cart', dish_id=dish.pk, quantity=parse_quantity(norm),
                             person=person.group(1).replace('nguoi', 'Người ').replace('  ', ' ').strip() if person else '')
        if error:
            return f'Món **{dish.name}** hiện không đặt được: {error}', []
        return f"Bạn bấm nút bên dưới để thêm **{result['quantity']} × {dish.name}** vào giỏ nhé.", ctx['actions']

    # recommendation by people / budget
    category = find_category(norm)
    district = find_district(norm)
    taste = next((t for t, words in {'Cay': ('cay',), 'Thanh đạm': ('thanh dam', 'nhe bung', 'it dau mo', 'an nhe'),
                                     'Ngọt': ('ngot',), 'Đậm đà': ('dam da',)}.items() if _has(norm, *words)), '')
    avoid = re.search(r'(?:khong an duoc|di ung|tranh|kieng|khong an)\s+([a-z ,]+?)(?:[.!?]|$| va | nhung )', norm)
    if adults and (money or _has(norm, 'goi y', 'an gi', 'chon mon', 'dat')):
        budget = money[0] if money else 80000 * adults + 50000 * children
        result, error = tool('recommend_meal', budget=budget, adults=adults, children=children, taste=taste, vegetarian=vegetarian,
                             avoid=avoid.group(1).strip() if avoid else '', meal=meal)
        if error or not result['results']:
            return (f"Với ngân sách {vnd_text(budget)} cho {adults} người lớn" + (f", {children} trẻ em" if children else '') +
                    ' mình chưa tìm được món phù hợp. Bạn thử tăng ngân sách hoặc bỏ bớt điều kiện nhé.'), []
        head = f"Gợi ý cho **{result['portions']}** (ngân sách {vnd_text(budget)}" + ('' if money else ', mình tạm tính') + '):'
        tail = '\n\nĐặt cho nhiều người? Ở trang món, mở *"Đặt cho nhóm"* để ghi tên từng người – cả nhóm thanh toán một lần.'
        return head + '\n' + _dish_lines(result['results'], reasons=True) + tail, []

    # general dish search
    if _has(norm, 'toi nay an gi', 'an gi', 'goi y', 'mon ngon', 'de xuat') and not (category or money or vegetarian):
        result, _ = tool('recommend_meal', budget=150000, adults=1, taste=taste, meal=meal or ('tối' if _has(norm, 'toi') else ''))
        if result and result['results']:
            note = '' if user.is_authenticated else '\n\n[Đăng nhập](/tai-khoan/dang-nhap/) để mình gợi ý theo bữa trưa và sở thích của bạn.'
            return 'Mấy món đang được yêu thích, hợp để thử:\n' + _dish_lines(result['results'], reasons=True) + note, []
    words = keywords(norm)
    base = dict(category=category.slug if category else '', max_price=money[0] if money else None, vegetarian=vegetarian,
                district=district or '', meal=meal, sort='rating' if _has(norm, 'ngon nhat', 'danh gia cao') else ('price' if _has(norm, 're') else 'popular'))
    for query in ([' '.join(words)] if len(words) > 1 else []) + sorted(words, key=len, reverse=True) + ['']:
        if not query and not any(v for v in base.values() if v not in ('popular', 'rating', 'price')):
            break
        result, _ = tool('search_dishes', query=query, limit=5, **base)
        if result and result['dishes']:
            filters = [x for x in [f'dưới {vnd_text(money[0])}' if money else '', 'món chay' if vegetarian else '',
                                   category.name if category else '', district or ''] if x]
            return ('Mình tìm được' + (f" ({', '.join(filters)})" if filters else '') + ':\n' + _dish_lines(result['dishes']) +
                    '\n\nBạn muốn đặt món nào, cứ nhắn *"đặt 2 phần …"* nhé.'), []
    return ('Xin lỗi, mình chưa hiểu ý bạn hoặc chưa có món phù hợp 😅\n' + WELCOME_MENU), []

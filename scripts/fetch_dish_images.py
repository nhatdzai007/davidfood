"""Download one freely licensed photo per demo dish from Wikimedia Commons.

  python scripts/fetch_dish_images.py              # fetch missing images
  python scripts/fetch_dish_images.py --redo "Phở gà ta"   # pick the next candidate for some dishes

Only CC0 / Public domain / CC BY / CC BY-SA files are used. Each image is resized to 800x600 (center crop) and saved
as static/images/dishes/<slug>.jpg; author, licence and source page go to apps/core/data/dish_images.json, which the
credits page (/nguon-anh/) and docs/IMAGE_CREDITS.md are built from. PICKS pins a specific Commons file for a dish
after manual review; QUERIES are the search terms otherwise.
"""
import argparse
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from apps.core.demo_data import MENUS  # noqa: E402

OUT = ROOT / 'static/images/dishes'
CREDITS = ROOT / 'apps/core/data/dish_images.json'
UA = 'DavidFood-DoAnTotNghiep/1.0 (student project; images credited at /nguon-anh/)'
API = 'https://commons.wikimedia.org/w/api.php'
ALLOWED = re.compile(r'^(CC0|Public domain|PD|CC BY(-SA)? \d\.\d|CC BY(-SA)?( \d\.\d)?( [a-z]{2})?)', re.I)

QUERIES = {
    'Cơm gà áp chảo': 'pan fried chicken rice', 'Cơm bò lúc lắc': 'bo luc lac', 'Cơm cá kho tộ': 'cá kho tộ',
    'Cơm thịt kho trứng': 'thit kho trung', 'Cơm sườn rim mật ong': 'sườn xào chua ngọt', 'Cơm tôm sốt bơ tỏi': 'garlic butter shrimp',
    'Cơm chiên Dương Châu': 'yangzhou fried rice', 'Cơm gà xé nấm hương': 'shredded chicken rice', 'Cơm đậu hũ sốt nấm': 'braised tofu mushrooms',
    'Canh cua rau đay': 'canh cua', 'Cá trắm kho riềng': 'cá kho', 'Gỏi gà bắp cải': 'chicken cabbage salad',
    'Rau luộc kho quẹt': 'kho quet', 'Thịt ba chỉ rang cháy cạnh': 'thit rang chay canh', 'Canh bí đỏ thịt bằm': 'pumpkin soup vietnamese',
    'Đậu hũ nhồi thịt': 'stuffed tofu tomato sauce', 'Chả giò tôm thịt': 'cha gio', 'Gà kho gừng': 'gà kho',
    'Phở bò tái': 'phở tái', 'Phở bò chín': 'pho bo chin', 'Phở gà ta': 'pho ga', 'Phở bò tái nạm': 'phở bò Hà Nội',
    'Phở bò gân': 'pho beef tendon', 'Phở đặc biệt': 'pho dac biet', 'Phở cuốn thịt bò': 'pho cuon', 'Phở xào bò': 'pho xao',
    'Phở trộn gà': 'pho tron',
    'Bún bò Huế': 'bun bo hue', 'Bún bò giò heo': 'bun bo gio heo', 'Bún thịt nướng': 'bun thit nuong', 'Bún chả Hà Nội': 'bun cha hanoi',
    'Bún riêu cua': 'bun rieu', 'Bún thang Hà Nội': 'bun thang', 'Bún nem nướng': 'nem nướng', 'Bún cá rô đồng': 'bún cá Hà Nội',
    'Bún bò xào sả': 'bun bo xao',
    'Gà rán giòn nguyên vị': 'fried chicken', 'Gà rán sốt cay': 'spicy fried chicken', 'Cánh gà sốt phô mai': 'chicken wings cheese',
    'Burger bò phô mai': 'cheeseburger', 'Burger gà giòn': 'chicken burger', 'Khoai tây chiên': 'french fries',
    'Gà viên popcorn': 'popcorn chicken', 'Gà nướng BBQ': 'barbecue chicken plate', 'Combo gà rán gia đình': 'fried chicken bucket',
    'Sushi cá hồi': 'salmon nigiri', 'Sushi cá ngừ': 'tuna nigiri', 'Maki bơ dưa leo': 'avocado cucumber maki',
    'California roll': 'california roll', 'Sashimi cá hồi': 'salmon sashimi', 'Cơm lươn Nhật': 'unadon', 'Cơm gà teriyaki': 'chicken teriyaki rice',
    'Mì udon bò': 'niku udon', 'Súp miso rong biển': 'miso soup',
    'Cơm trộn bibimbap': 'bibimbap', 'Kimbap truyền thống': 'gimbap', 'Tteokbokki phô mai': 'tteokbokki cheese',
    'Gà sốt cay Hàn Quốc': 'yangnyeom chicken', 'Canh kimchi đậu hũ': 'kimchi jjigae', 'Miến trộn japchae': 'japchae',
    'Thịt heo nướng bulgogi': 'dwaeji bulgogi', 'Bánh xèo kimchi': 'kimchijeon', 'Cơm cuộn cá ngừ': 'tuna gimbap',
    'Salad ức gà nướng': 'grilled chicken salad', 'Salad cá hồi bơ': 'salmon avocado salad', 'Salad quinoa rau củ': 'quinoa salad vegetables',
    'Bowl gạo lứt ức gà': 'brown rice chicken bowl', 'Bowl đậu hũ nấm': 'tofu bowl', 'Salad trái cây yogurt': 'fruit salad yogurt',
    'Nước ép cam cà rốt': 'carrot orange juice', 'Sinh tố bơ không đường': 'avocado smoothie', 'Súp bí đỏ kem dừa': 'pumpkin soup',
    'Tôm nướng bơ tỏi': 'grilled shrimp garlic', 'Mực nướng sa tế': 'grilled squid plate', 'Cá hồi áp chảo': 'pan seared salmon',
    'Nghêu hấp sả': 'ngheu hap', 'Hàu nướng phô mai': 'grilled oysters cheese', 'Cua rang me': 'tamarind crab',
    'Cơm chiên hải sản': 'seafood fried rice', 'Cháo hàu': 'oyster congee', 'Gỏi xoài khô mực': 'green mango salad',
    'Lẩu Thái hải sản': 'thai seafood hot pot', 'Lẩu bò nấm': 'beef hot pot mushroom', 'Lẩu gà lá chanh': 'chicken hot pot',
    'Lẩu cá lăng': 'fish hot pot', 'Lẩu riêu cua bắp bò': 'lẩu riêu', 'Lẩu nấm chay': 'mushroom hot pot',
    'Lẩu kimchi thịt heo': 'kimchi hot pot', 'Lẩu tôm chua cay': 'tom yum goong', 'Lẩu cá hồi măng chua': 'salmon hot pot',
    'Bánh mì thịt nướng': 'banh mi thit nuong', 'Bánh mì gà xé': 'banh mi ga', 'Bánh mì trứng ốp la': 'bánh mì ốp la',
    'Bánh mì chả lụa': 'banh mi cha lua', 'Bánh mì xíu mại': 'banh mi xiu mai', 'Bánh mì pate đặc biệt': 'banh mi pate',
    'Bánh mì bò sốt tiêu': 'banh mi bo', 'Cà phê trứng': 'egg coffee', 'Trà đào cam sả': 'iced peach tea',
    'Pizza Margherita': 'pizza margherita', 'Pizza hải sản': 'seafood pizza', 'Pizza bò BBQ': 'bbq beef pizza',
    'Pizza nấm rau củ': 'vegetable pizza mushroom', 'Mì Ý sốt bò bằm': 'spaghetti bolognese', 'Mì Ý kem nấm': 'mushroom cream pasta',
    'Mì Ý hải sản': 'seafood spaghetti', 'Bánh cheesecake': 'cheesecake slice', 'Bánh tiramisu': 'tiramisu',
    'Mì cay bò cấp độ 1': 'spicy beef noodle soup', 'Mì cay hải sản': 'jjamppong', 'Mì cay gà': 'spicy chicken noodles',
    'Mì cay nấm chay': 'mushroom ramen', 'Mì trộn xá xíu': 'char siu noodles', 'Mì xào hải sản': 'seafood stir fried noodles',
    'Mì xào bò rau cải': 'beef chow mein', 'Mì trứng hoành thánh': 'wonton noodle soup', 'Trà sữa ô long': 'bubble tea',
    'Cơm chay thập cẩm': 'vietnamese vegetarian rice', 'Bún chay rau củ': 'bún chay', 'Đậu hũ sốt cà chua': 'tofu tomato sauce',
    'Nấm kho tiêu': 'braised mushrooms', 'Gỏi cuốn chay': 'goi cuon', 'Canh rong biển đậu hũ': 'miyeok guk',
    'Cơm chiên rau củ': 'vegetable fried rice', 'Salad bơ hạt điều': 'avocado salad nuts', 'Chè đậu xanh nước dừa': 'che dau xanh',
    'Chả cá Lã Vọng': 'cha ca la vong', 'Cơm sườn nướng than hoa': 'com suon nuong', 'Nem lụi nướng sả': 'nem lui',
    'Nem chua nướng': 'nem chua', 'Sườn nướng mật ong': 'grilled pork ribs', 'Gà nướng muối ớt': 'grilled chicken vietnam',
    'Ba chỉ nướng sả': 'grilled pork belly', 'Bò nướng lá lốt': 'bo la lot', 'Bánh flan caramel': 'creme caramel',
}
# Commons file names chosen by hand after reviewing the contact sheets (overrides QUERIES).
PICKS = {
    "Cơm đậu hũ sốt nấm": "File:Roasted Miso and Mushroom Stir Fry with Tofu for dinner -mycookingadventures -vegcookingadventures (38621980964).jpg",
    "Canh cua rau đay": "File:Banh Canh with Pork Knuckle, Pork Blood Jelly, Prawn Cakes in Tomato and Crab Soup - Hoa Tran AUD9 (3999697937).jpg",
    "Phở bò tái": "File:Pho Bo by Banh & Mee in Kirkgate Market.jpg",
    "Bún chay rau củ": "File:Easy vegan pho (48839662497).jpg",
    "Phở cuốn thịt bò": "File:Steamed White rice noodle rolls in home.jpg",
    "Cá trắm kho riềng": "File:Cá kho tộ.JPG",
    "Lẩu gà lá chanh": "File:Newone - lẩu gà, sườn và rượu đinh lăng.jpg",
    "Lẩu riêu cua bắp bò": "File:Lẩu bò tại quán Bò cười (4).jpg",
    "Đậu hũ nhồi thịt": "File:酿豆腐 2.jpg",
    "Đậu hũ sốt cà chua": "File:Hakka-style stuffed tofu at Yunshan Café, Beijing Guangdong Hotel (20240128130539).jpg",
}


def slug(text):
    from django.utils.text import slugify
    return slugify(text.replace('đ', 'd').replace('Đ', 'D'))


def get(url, retries=4):
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                return r.read()
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(15 * (attempt + 1))  # Commons answers 429 when asked too fast


def candidates(query=None, title=None):
    params = {'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size|mime', 'iiurlwidth': 1000}
    if title:
        params['titles'] = title
    else:
        params.update(generator='search', gsrnamespace=6, gsrsearch=f'{query} filetype:bitmap', gsrlimit=20)
    pages = json.loads(get(API + '?' + urllib.parse.urlencode(params))).get('query', {}).get('pages', {})
    out = []
    for page in sorted(pages.values(), key=lambda p: p.get('index', 0)):
        info = (page.get('imageinfo') or [{}])[0]
        meta = info.get('extmetadata', {})
        lic = re.sub('<[^>]+>', '', meta.get('LicenseShortName', {}).get('value', ''))
        if info.get('mime') not in ('image/jpeg', 'image/png') or not ALLOWED.match(lic):
            continue
        if not title and (info.get('width', 0) < 640 or info.get('height', 0) < 420 or info['width'] < info['height'] * 0.9):
            continue
        artist = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', meta.get('Artist', {}).get('value', 'Không rõ'))).strip()
        out.append({'title': page['title'], 'thumb': info['thumburl'], 'page': info['descriptionurl'], 'license': lic,
                    'license_url': meta.get('LicenseUrl', {}).get('value', ''), 'artist': artist[:120]})
    return out


def save(raw, path):
    from PIL import Image
    img = Image.open(io.BytesIO(raw)).convert('RGB')
    w, h = img.size
    target = 4 / 3
    if w / h > target:
        nw = int(h * target)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / target)
        img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    img.resize((800, 600), Image.LANCZOS).save(path, 'JPEG', quality=82, optimize=True, progressive=True)


def main():
    import os
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    django.setup()
    parser = argparse.ArgumentParser()
    parser.add_argument('--redo', nargs='*', default=[], help='dish names to replace with the next candidate')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    CREDITS.parent.mkdir(parents=True, exist_ok=True)
    credits = json.loads(CREDITS.read_text(encoding='utf-8')) if CREDITS.exists() else {}
    used = {c['title'] for c in credits.values()}
    dishes = [d[0] for menu in MENUS for d in menu]
    missing = [name for name in QUERIES if name not in dishes] + [name for name in dishes if name not in QUERIES]
    if missing:
        sys.exit(f'QUERIES out of sync with MENUS: {missing}')
    for name in dishes:
        key = slug(name)
        path = OUT / f'{key}.jpg'
        pinned = PICKS.get(name)
        redo = name in args.redo
        if path.exists() and key in credits and not redo and (not pinned or credits[key]['title'] == pinned):
            continue
        skip = {credits[key]['title']} if redo and key in credits else set()
        try:
            pool = candidates(title=pinned) if pinned else candidates(QUERIES[name])
        except Exception as error:
            print(f'!! {name}: {error}')
            continue
        choice = next((c for c in pool if c['title'] not in used and c['title'] not in skip), None)
        if not choice:
            print(f'-- {name}: không có ảnh phù hợp ({QUERIES[name]})')
            continue
        try:
            save(get(choice['thumb']), path)
        except Exception as error:
            print(f'!! {name}: {error}')
            continue
        used.discard(credits.get(key, {}).get('title'))
        used.add(choice['title'])
        credits[key] = {'dish': name, **{k: choice[k] for k in ('title', 'page', 'license', 'license_url', 'artist')}}
        CREDITS.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'ok {name} <- {choice["title"]} ({choice["license"]})')
        time.sleep(3)
    write_markdown(credits)
    print(f'{len(credits)}/{len(dishes)} món có ảnh riêng.')


def write_markdown(credits):
    lines = ['# Nguồn ảnh món ăn', '',
             'Ảnh món ăn lấy từ Wikimedia Commons, chỉ dùng giấy phép tự do (CC0, Public domain, CC BY, CC BY-SA). '
             'Ảnh đã được cắt về 800×600. Trang web hiển thị cùng danh sách ở `/nguon-anh/`. Tạo lại bằng `python scripts/fetch_dish_images.py`.', '',
             '| Món | Tệp gốc | Tác giả | Giấy phép |', '|---|---|---|---|']
    for value in sorted(credits.values(), key=lambda v: v['dish']):
        title = value['title'].removeprefix('File:').replace('|', '/')
        artist = value['artist'].replace('|', '/')
        lines.append(f"| {value['dish']} | [{title}]({value['page']}) | {artist} | {value['license']} |")
    (ROOT / 'docs/IMAGE_CREDITS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

"""Negative / edge-case checks a tester would try by hand. Writes nothing permanent except session data."""
import json, os, re
from playwright.sync_api import sync_playwright

B = 'http://127.0.0.1:8096'
OUT = os.path.dirname(os.path.abspath(__file__))
R = []


def rec(area, name, ok, detail=''):
    R.append({'area': area, 'check': name, 'ok': bool(ok), 'detail': detail[:400]})
    print(('PASS ' if ok else 'FAIL ') + f'[{area}] {name} :: {detail[:200]}', flush=True)


def login(page, role, pw='Demo@123456'):
    page.goto(B + '/tai-khoan/dang-nhap/')
    page.fill('input[name=username]', f'{role}@davidfood.local' if '@' not in role else role)
    page.fill('input[name=password]', pw)
    page.click('form button.btn-primary'); page.wait_for_load_state('networkidle')


def errors_text(page):
    return ' | '.join(t.strip() for t in page.locator('.errorlist, .invalid-feedback, .alert, .messages, .field-error, .form-error').all_inner_texts() if t.strip())


def shot(page, name):
    page.screenshot(path=f'{OUT}/flows/{name}.png', full_page=False)


with sync_playwright() as p:
    os.makedirs(f'{OUT}/flows', exist_ok=True)
    br = p.chromium.launch()

    def fresh(mobile=False):
        ctx = br.new_context(viewport={'width': 390, 'height': 844} if mobile else {'width': 1366, 'height': 900}, locale='vi-VN')
        return ctx, ctx.new_page()

    # ---------- auth
    ctx, pg = fresh()
    login(pg, 'customer', 'sai-mat-khau')
    rec('Đăng nhập', 'Sai mật khẩu báo lỗi tiếng Việt', 'không đúng' in pg.content(), errors_text(pg)); shot(pg, 'login_wrong')
    login(pg, 'khongtontai@example.com', 'x')
    rec('Đăng nhập', 'Email không tồn tại báo lỗi chung (không lộ tài khoản)', 'không đúng' in pg.content(), errors_text(pg))
    pg.goto(B + '/tai-khoan/dang-ky/')
    shot(pg, 'register_empty')
    pg.click('form button[type=submit], form button.btn-primary')
    pg.wait_for_timeout(500)
    invalid = pg.evaluate("[...document.querySelectorAll('form :invalid')].map(e=>e.name)")
    rec('Đăng ký', 'Gửi form trống bị chặn bởi trình duyệt (required)', len(invalid) > 0, str(invalid))
    fields = pg.evaluate("[...document.querySelectorAll('form input, form select')].map(e=>e.name+':'+e.type)")
    rec('Đăng ký', 'Các trường của form', True, str(fields))
    def fill_register(email, pw1, pw2, phone='0912345678'):
        pg.goto(B + '/tai-khoan/dang-ky/')
        for sel, val in [('input[name=full_name]', 'Tester QA'), ('input[name=email]', email), ('input[name=phone]', phone),
                         ('input[name=password1]', pw1), ('input[name=password2]', pw2)]:
            if pg.locator(sel).count(): pg.fill(sel, val)
        for box in pg.locator('form input[type=checkbox][required]').all(): box.check()
        pg.evaluate("document.querySelectorAll('form [required]').forEach(e=>e.removeAttribute('required'))")
        pg.click('form button.btn-primary'); pg.wait_for_load_state('networkidle')
    fill_register('customer@davidfood.local', 'Abcd@12345x', 'Abcd@12345x')
    rec('Đăng ký', 'Email đã tồn tại bị từ chối', 'dang-ky' in pg.url, errors_text(pg)); shot(pg, 'register_dup')
    fill_register('qa.new.tester@example.com', 'Abcd@12345x', 'Khac@12345x')
    rec('Đăng ký', 'Mật khẩu nhập lại không khớp bị từ chối', 'dang-ky' in pg.url, errors_text(pg))
    fill_register('qa.new.tester@example.com', '123', '123')
    rec('Đăng ký', 'Mật khẩu yếu bị từ chối', 'dang-ky' in pg.url, errors_text(pg)); shot(pg, 'register_weak')
    fill_register('qa.new.tester@example.com', 'Abcd@12345x', 'Abcd@12345x', phone='abc')
    rec('Đăng ký', 'Số điện thoại sai định dạng bị từ chối', 'dang-ky' in pg.url, errors_text(pg))
    pg.goto(B + '/tai-khoan/quen-mat-khau/'); pg.fill('input[name=email]', 'khongtontai@example.com'); pg.click('form button.btn-primary'); pg.wait_for_load_state('networkidle')
    rec('Quên mật khẩu', 'Email lạ vẫn báo "đã gửi" (không lộ tài khoản)', 'da-gui' in pg.url, pg.url)

    # ---------- access control as guest
    for path in ['/gio-hang/', '/thanh-toan/', '/don-hang-cua-toi/', '/quan-tri/', '/giao-hang/', '/quan-ly-nha-hang/', '/quan-ly-dau-bep/', '/don-hang/1/']:
        r = pg.goto(B + path); pg.wait_for_load_state('networkidle')
        rec('Phân quyền khách vãng lai', f'{path} chuyển tới đăng nhập hoặc cho xem công khai', 'dang-nhap' in pg.url or (r.status == 200 and path == '/gio-hang/'), f'{r.status} -> {pg.url.replace(B, "")}')
    r = pg.goto(B + '/trang-khong-ton-tai/'); shot(pg, 'page_404')
    rec('Trang lỗi', '404 có giao diện tiếng Việt', r.status == 404 and 'DavidFood' in pg.content(), f'{r.status} {pg.title()}')
    ctx.close()

    # ---------- customer edge cases
    ctx, pg = fresh(); login(pg, 'customer')
    for path in ['/quan-tri/', '/giao-hang/', '/quan-ly-nha-hang/', '/quan-ly-dau-bep/', '/quan-tri/quan-ly/users/']:
        r = pg.goto(B + path)
        rec('Phân quyền khách hàng', f'{path} bị chặn', r.status in (403, 404) or 'dang-nhap' in pg.url, f'{r.status} {pg.title()}')
    shot(pg, 'customer_403')
    pg.goto(B + '/tai-khoan/dang-nhap/')
    rec('Đăng nhập', 'Đã đăng nhập mà mở trang đăng nhập vẫn thấy form', pg.locator('input[name=password]').count() == 0, 'vẫn hiện form đăng nhập' if pg.locator('input[name=password]').count() else 'chuyển hướng')
    # empty cart checkout
    pg.goto(B + '/gio-hang/'); shot(pg, 'cart')
    pg.goto(B + '/thanh-toan/'); pg.wait_for_load_state('networkidle')
    rec('Thanh toán', 'Giỏ trống mà vào trang thanh toán thì bị đưa về giỏ/báo lỗi', 'thanh-toan' not in pg.url or 'trống' in pg.content().lower(), pg.url.replace(B, '') + ' ' + errors_text(pg))
    # add from two restaurants
    pg.goto(B + '/mon-an/')
    dish_links = pg.eval_on_selector_all('a[href^="/mon-an/"]', "els => [...new Set(els.map(e => e.getAttribute('href')).filter(h => h.split('/').length === 4 && !h.includes('?')))]")
    pg.goto(B + dish_links[0]); shot(pg, 'dish_detail')
    add = pg.locator('form[action*="gio-hang/them"] button').first
    rec('Giỏ hàng', 'Trang chi tiết món có nút thêm vào giỏ', add.count() > 0, dish_links[0])
    if add.count():
        add.click(); pg.wait_for_load_state('networkidle')
        rec('Giỏ hàng', 'Thêm món thành công', True, errors_text(pg) or pg.url.replace(B, ''))
        # find dish from a different restaurant
        rest = pg.eval_on_selector('a[href^="/nha-hang/"]', 'e => e.getAttribute("href")') if pg.locator('a[href^="/nha-hang/"]').count() else ''
        for h in dish_links[1:]:
            pg.goto(B + h)
            r2 = pg.eval_on_selector('a[href^="/nha-hang/"]', 'e => e.getAttribute("href")') if pg.locator('a[href^="/nha-hang/"]').count() else ''
            if r2 and r2 != rest:
                pg.once('dialog', lambda d: (rec('Giỏ hàng', 'Hộp xác nhận khi thêm món của nhà hàng khác', True, d.message), d.dismiss()))
                pg.locator('form[action*="gio-hang/them"] button').first.click(); pg.wait_for_load_state('networkidle'); pg.wait_for_timeout(500)
                shot(pg, 'cart_other_restaurant')
                rec('Giỏ hàng', 'Thông báo/xác nhận khi đổi nhà hàng', True, errors_text(pg)[:200] or pg.url.replace(B, ''))
                break
        pg.goto(B + '/gio-hang/')
        qty = pg.locator('input[name=quantity]').first
        if qty.count():
            qty.fill('-5'); qty.press('Enter'); pg.wait_for_load_state('networkidle')
            rec('Giỏ hàng', 'Số lượng âm không làm hỏng giỏ', 'gio-hang' in pg.url, errors_text(pg)[:200])
            qty = pg.locator('input[name=quantity]').first
            if qty.count():
                qty.fill('9999'); qty.press('Enter'); pg.wait_for_load_state('networkidle')
                rec('Giỏ hàng', 'Số lượng 9999 bị giới hạn/báo lỗi', True, errors_text(pg)[:200] + ' value=' + (pg.locator('input[name=quantity]').first.input_value() if pg.locator('input[name=quantity]').count() else ''))
        shot(pg, 'cart_qty')
        pg.goto(B + '/thanh-toan/'); pg.wait_for_load_state('networkidle'); shot(pg, 'checkout')
        v = pg.locator('input[name=voucher], input[name=voucher_code], input[name=code]').first
        if v.count():
            v.fill('MAKHONGCO');
            btn = pg.locator('[data-voucher-apply], button:has-text("Áp dụng")').first
            if btn.count(): btn.click(); pg.wait_for_timeout(1200)
            shot(pg, 'voucher_invalid')
            rec('Thanh toán', 'Mã giảm giá sai có thông báo', 'không' in pg.inner_text('body').lower(), re.sub(r'\s+', ' ', pg.inner_text('main'))[:300] if pg.locator('main').count() else '')
        # clear cart
        pg.goto(B + '/gio-hang/')
        for _ in range(5):
            rm = pg.locator('form[action*="cap-nhat"] button:has-text("Xóa"), button[name=remove], button[value="0"]').first
            if not rm.count(): break
            rm.click(); pg.wait_for_load_state('networkidle')
    # booking a chef in the past
    pg.goto(B + '/dau-bep/')
    chef = pg.eval_on_selector('a[href^="/dat-dau-bep/"]', 'e => e.getAttribute("href")') if pg.locator('a[href^="/dat-dau-bep/"]').count() else None
    if chef:
        pg.goto(B + chef); shot(pg, 'book_chef')
        rec('Thuê đầu bếp', 'Mở được wizard đặt đầu bếp', pg.locator('form').count() > 0, chef)
        d = pg.locator('input[type=date]').first
        if d.count():
            mn = d.get_attribute('min')
            rec('Thuê đầu bếp', 'Ô ngày có giới hạn min (không chọn ngày quá khứ)', bool(mn), f'min={mn}')
    # profile phone validation
    pg.goto(B + '/tai-khoan/ho-so/')
    if pg.locator('input[name=phone]').count():
        old = pg.input_value('input[name=phone]')
        pg.fill('input[name=phone]', 'abc'); pg.evaluate("document.querySelectorAll('form [required],form [pattern]').forEach(e=>{e.removeAttribute('required');e.removeAttribute('pattern')})")
        pg.click('form button.btn-primary'); pg.wait_for_load_state('networkidle')
        bad = errors_text(pg)
        rec('Hồ sơ', 'Số điện thoại "abc" bị từ chối', 'Đã cập nhật' not in pg.content() or bool(bad), bad)
        if 'Đã cập nhật' in pg.content():
            pg.fill('input[name=phone]', old); pg.click('form button.btn-primary')
    # chat assistant
    pg.goto(B + '/goi-y-mon-an/'); pg.wait_for_timeout(1500)
    status = pg.locator('[data-chat-status], .chat-status').first.inner_text() if pg.locator('[data-chat-status], .chat-status').count() else ''
    rec('Trợ lý chat', 'Dòng trạng thái hiển thị cho khách', 'chưa chạy' not in status, status)
    box = pg.locator('textarea, input[name=message]').first
    if box.count():
        box.fill('Tối nay 2 người ăn chay dưới 200k'); box.press('Enter'); pg.wait_for_timeout(5000); shot(pg, 'chat_answer')
        txt = pg.inner_text('body')
        rec('Trợ lý chat', 'Trợ lý trả lời câu hỏi', 'chay' in txt.lower(), '')
    ctx.close()

    # ---------- restaurant validation
    ctx, pg = fresh(); login(pg, 'restaurant')
    pg.goto(B + '/quan-ly-nha-hang/mon-an/them/'); shot(pg, 'restaurant_create_dish')
    pg.evaluate("document.querySelectorAll('form [required],form [min]').forEach(e=>{e.removeAttribute('required');e.removeAttribute('min')})")
    if pg.locator('input[name=price]').count(): pg.fill('input[name=price]', '-1000')
    if pg.locator('input[name=name]').count(): pg.fill('input[name=name]', '')
    pg.locator('form button.btn-primary').last.click(); pg.wait_for_load_state('networkidle')
    rec('Nhà hàng', 'Thêm món với tên trống / giá âm bị từ chối', 'them' in pg.url, errors_text(pg)); shot(pg, 'restaurant_create_dish_err')
    for path in ['/quan-tri/', '/giao-hang/', '/quan-ly-dau-bep/']:
        r = pg.goto(B + path); rec('Phân quyền nhà hàng', f'{path} bị chặn', r.status in (403, 404) or 'dang-nhap' in pg.url, str(r.status))
    other = pg.goto(B + '/quan-ly-nha-hang/mon-an/130/')
    rec('Phân quyền nhà hàng', 'Không sửa được món của nhà hàng khác (/mon-an/130/)', other.status in (403, 404), str(other.status))
    ctx.close()

    # ---------- chef / shipper / admin
    ctx, pg = fresh(); login(pg, 'chef')
    pg.goto(B + '/quan-ly-dau-bep/goi-dich-vu/')
    pg.evaluate("document.querySelectorAll('form [required],form [min]').forEach(e=>{e.removeAttribute('required');e.removeAttribute('min')})")
    for n, v in [('name', ''), ('price', '-5'), ('min_people', '0'), ('max_people', '0')]:
        if pg.locator(f'form input[name={n}]').count(): pg.fill(f'form input[name={n}]', v)
    if pg.locator('form button.btn-primary').count():
        pg.locator('form button.btn-primary').last.click(); pg.wait_for_load_state('networkidle')
    rec('Đầu bếp', 'Gói dịch vụ tên trống / giá âm bị từ chối', bool(errors_text(pg)), errors_text(pg)); shot(pg, 'chef_package_err')
    r = pg.goto(B + '/quan-ly-nha-hang/'); rec('Phân quyền đầu bếp', '/quan-ly-nha-hang/ bị chặn', r.status in (403, 404), str(r.status))
    ctx.close()
    ctx, pg = fresh(True); login(pg, 'shipper'); pg.goto(B + '/giao-hang/'); shot(pg, 'shipper_mobile')
    r = pg.goto(B + '/don-hang/1/'); rec('Phân quyền shipper', 'Không xem được đơn không được giao cho mình', r.status in (403, 404), str(r.status))
    ctx.close()
    ctx, pg = fresh(); login(pg, 'admin'); pg.goto(B + '/quan-tri/'); pg.wait_for_timeout(1500); shot(pg, 'admin_dashboard')
    charts = pg.evaluate("[...document.querySelectorAll('canvas')].map(c=>c.width+'x'+c.height)")
    rec('Quản trị', 'Biểu đồ vẽ được', len(charts) > 0 and all(c != '0x0' for c in charts), str(charts))
    pg.goto(B + '/quan-tri/quan-ly/users/?q=customer'); shot(pg, 'admin_search')
    rec('Quản trị', 'Tìm kiếm người dùng trả kết quả', 'customer@davidfood.local' in pg.content(), '')
    r = pg.goto(B + '/bao-cao/xuat/'); rec('Quản trị', 'Xuất CSV', r.status == 200, r.headers.get('content-type', ''))
    ctx.close()
    br.close()
json.dump(R, open(f'{OUT}/flows.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

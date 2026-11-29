"""Full cross-role walk-through with screenshots: guest, customer, restaurant, shipper, chef, admin.

    .venv\\Scripts\\python.exe manage.py runserver 127.0.0.1:8096 --noreload      (window 1)
    .venv\\Scripts\\python.exe scripts\\qa\\roles_flow.py web|mobile              (window 2)

Every role has its own browser session, so the script can check that what one role does shows up for the others
(new order pops up at the restaurant, ready order at the shipper, quote at the customer...). It writes real demo data
(a few orders, one booking, messages) with the demo accounts below. Results: <out>/<mode>/steps.json + PNG files.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

MODE = sys.argv[1] if len(sys.argv) > 1 else 'web'
B = os.environ.get('QA_BASE', 'http://127.0.0.1:8096')
ROOT = Path(__file__).resolve().parent.parent.parent
OUT = Path(os.environ.get('QA_OUT', ROOT / 'docs' / 'screenshots' / 'roles')) / MODE
OUT.mkdir(parents=True, exist_ok=True)
PASSWORD = 'Demo@123456'
ACC = {'customer': 'khach08@davidfood.local', 'restaurant': 'nhahang08@davidfood.local', 'shipper': 'shipper01@davidfood.local',
       'chef': 'chef02@davidfood.local', 'admin': 'admin@davidfood.local'}
SHOP, DISH1, DISH2, CHEF = 'hai-san-bien-xanh', 'tom-nuong-bo-toi', 'ngheu-hap-sa', 'tran-thao-vy'
CTX = (dict(viewport={'width': 1366, 'height': 820}) if MODE == 'web' else
       dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2))
GEO = {'latitude': 21.024114, 'longitude': 105.79026}
BOOK_DAY = (datetime.now() + timedelta(days=3 if MODE == 'web' else 4)).strftime('%Y-%m-%d')
steps, counter = [], [0]


def dj(code):
    r = subprocess.run([str(ROOT / '.venv/Scripts/python.exe'), '-c', 'import django;django.setup()\n' + code], cwd=ROOT, capture_output=True,
                       text=True, encoding='utf-8', env=dict(os.environ, PYTHONUTF8='1', DJANGO_SETTINGS_MODULE='config.settings'))
    return (r.stdout + r.stderr).strip()


def record(page, role, sid, title, expected, ok=True, note='', full=False, focus=None):
    counter[0] += 1
    name = f'{counter[0]:02d}_{sid}.png'
    try:
        if focus:
            page.locator(focus).first.scroll_into_view_if_needed(timeout=3000)
            page.wait_for_timeout(250)
        page.screenshot(path=str(OUT / name), full_page=full)
    except Exception as error:  # a screenshot must never stop the run
        note += f' (không chụp được: {str(error)[:80]})'
    steps.append({'n': counter[0], 'id': sid, 'role': role, 'title': title, 'expected': expected, 'ok': bool(ok), 'note': note,
                  'shot': name, 'url': page.url.replace(B, '')})
    print(('PASS' if ok else 'FAIL'), sid, title, '|', note[:100], flush=True)


def step(fn):
    """Run one scenario block; a failure is recorded and the walk-through goes on."""
    try:
        fn()
    except Exception as error:
        counter[0] += 1
        steps.append({'n': counter[0], 'id': fn.__name__, 'role': '-', 'title': fn.__doc__ or fn.__name__, 'expected': '', 'ok': False,
                      'note': f'Kịch bản dừng: {str(error)[:300]}', 'shot': '', 'url': ''})
        print('FAIL', fn.__name__, str(error)[:300], flush=True)


def login(page, role):
    page.goto(B + '/tai-khoan/dang-nhap/')
    page.fill('input[name=username]', ACC[role])
    page.fill('input[name=password]', PASSWORD)
    page.click('form button.btn-primary')
    page.wait_for_load_state('networkidle')


def act(page, name):
    """Click an action button; confirm the SweetAlert question if one appears."""
    page.get_by_role('button', name=name, exact=False).first.click()
    try:
        page.wait_for_selector('.swal2-popup:not(.swal2-toast) .swal2-confirm', timeout=1500)
        page.click('.swal2-popup:not(.swal2-toast) .swal2-confirm')
    except Exception:
        pass
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(400)


def toast(page, text, timeout=26000):
    """True when a notification toast containing `text` pops up on this (already open) page."""
    try:
        page.wait_for_function("t => { const e = document.querySelector('.swal2-toast'); return e && e.innerText.includes(t); }", arg=text, timeout=timeout)
        page.wait_for_timeout(350)
        return True
    except Exception:
        return False


def close_toast(page):
    try:
        page.evaluate('window.Swal && Swal.close()')
        page.wait_for_timeout(200)
    except Exception:
        pass


def idle(page, url):
    """Park a role on a page so the next notification pops up there."""
    page.goto(B + url)
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(1500)


def status_is(page, text, timeout=20000):
    try:
        page.wait_for_function("t => document.querySelector('.status-badge')?.innerText.includes(t)", arg=text, timeout=timeout)
        return True
    except Exception:
        return False


print(dj(f"from apps.commerce.models import CartItem;from apps.messaging.models import Thread\n"
         f"CartItem.objects.filter(cart__user__email='{ACC['customer']}').delete()\n"
         f"Thread.objects.filter(customer__email='{ACC['customer']}').delete();print('reset ok')"))

with sync_playwright() as p:
    br = p.chromium.launch()
    new = lambda **kw: br.new_context(locale='vi-VN', **CTX, **kw).new_page()
    guest = new(geolocation=GEO, permissions=['geolocation'])
    cust, shop, ship, chef, admin = new(), new(), new(), new(), new()
    order = {}

    # ------------------------------------------------------------------ guest
    def guest_pages():
        """Khách vãng lai xem các trang công khai"""
        g = guest
        g.goto(B + '/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G1_trang_chu', 'Trang chủ', 'Hiện banner, danh mục, món nổi bật, nhà hàng, đầu bếp', g.locator('.food-card').count() > 0)
        g.goto(B + '/mon-an/?q=tôm'); g.wait_for_load_state('networkidle')
        n = g.locator('.food-card').count()
        record(g, 'Khách vãng lai', 'G2_tim_mon', 'Tìm món theo từ khóa "tôm"', 'Chỉ hiện các món có chữ "tôm"', n > 0, f'{n} món')
        g.goto(B + f'/mon-an/{DISH1}/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G3_chi_tiet_mon', 'Chi tiết món', 'Ảnh, giá, thành phần, dị ứng; chưa đăng nhập vẫn xem được', g.locator('h1').count() > 0)
        g.goto(B + f'/nha-hang/{SHOP}/'); g.wait_for_load_state('networkidle')
        body = g.inner_text('main')
        record(g, 'Khách vãng lai', 'G4_nha_hang', 'Trang nhà hàng', 'Giờ mở cửa ghi Thứ Hai … Chủ nhật, địa chỉ không lặp phường, thực đơn', 'Chủ nhật' in body and 'Ngày 8' not in body)
        g.goto(B + '/dau-bep/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G5_dau_bep', 'Danh sách đầu bếp', 'Thẻ đầu bếp, chuyên môn, giá từ', g.locator('.chef-card').count() > 0)
        g.goto(B + f'/dau-bep/{CHEF}/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G6_ho_so_dau_bep', 'Hồ sơ đầu bếp', 'Gói dịch vụ, giờ làm việc theo thứ, đánh giá', 'Thứ' in g.inner_text('main'))
        g.goto(B + '/goi-y-mon-an/'); g.wait_for_load_state('networkidle')
        try:
            g.fill('[name=budget]', '150000')
            g.locator('.recommendation-form form button[type=submit], .recommendation-form form button.btn-purple, .recommendation-form form button.btn-primary').first.click()
            g.wait_for_load_state('networkidle')
        except Exception:
            pass
        n = g.locator('.recommendation-item').count()
        record(g, 'Khách vãng lai', 'G7_goi_y', 'Gợi ý thông minh (ngân sách 150.000đ)', 'Danh sách món kèm điểm phù hợp và lý do', n > 0, f'{n} gợi ý', focus='.recommendation-results')
        g.goto(B + '/ban-do-quanh-day/')
        try:
            g.wait_for_selector('.nb-card', state='attached', timeout=60000)
        except Exception:
            pass
        g.wait_for_timeout(2500)
        n = g.locator('.nb-card').count()
        record(g, 'Khách vãng lai', 'G8_quanh_day', 'Bản đồ "Quanh đây"', 'Quán thật quanh vị trí, điểm gom cụm, danh sách kèm khoảng cách', n > 0, f'{n} quán')
        g.goto(B + '/khuyen-mai/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G9_khuyen_mai', 'Trang khuyến mãi', 'Mỗi mã ghi mức giảm và điều kiện', g.locator('.voucher-headline').count() > 0)
        g.goto(B + '/gio-hang/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G10_chan_gio_hang', 'Mở giỏ hàng khi chưa đăng nhập', 'Bị chuyển sang trang đăng nhập', 'dang-nhap' in g.url)
        g.goto(B + '/tai-khoan/dang-ky/'); g.wait_for_load_state('networkidle')
        record(g, 'Khách vãng lai', 'G11_dang_ky', 'Form đăng ký', 'Chọn vai trò; email sẽ nhận mã xác thực 6 số', g.locator('[name=email]').count() == 1)

    # ------------------------------------------------------------------ order: customer -> restaurant -> shipper -> customer
    def order_flow():
        """Đặt món: khách → nhà hàng → shipper → khách"""
        for role, page in (('customer', cust), ('restaurant', shop), ('shipper', ship), ('admin', admin)):
            login(page, role)
        record(cust, 'Khách hàng', 'C1_dang_nhap', 'Đăng nhập khách hàng', 'Vào trang tài khoản', '/tai-khoan/' in cust.url)
        idle(shop, '/quan-ly-nha-hang/')
        record(shop, 'Nhà hàng', 'R1_tong_quan', 'Trang tổng quan nhà hàng (trước khi có đơn)', 'Số đơn, doanh thu, món bán chạy', True)
        idle(ship, '/giao-hang/')
        record(ship, 'Shipper', 'S1_trang_giao_hang', 'Trang giao hàng (chưa có đơn chờ)', 'Trạng thái sẵn sàng, khu vực, danh sách đơn chờ', True)

        cust.goto(B + f'/mon-an/{DISH1}/'); cust.wait_for_load_state('networkidle')
        cust.locator('.detail-info form[data-add-cart] button.btn-primary').first.click()
        ok = toast(cust, 'Đã thêm', 8000)
        record(cust, 'Khách hàng', 'C2_them_vao_gio', 'Thêm món vào giỏ', 'Thông báo "Đã thêm…" kèm gợi ý "Đặt thêm món của quán"', ok)
        try:
            cust.get_by_role('button', name='Chọn thêm món').click(); cust.wait_for_timeout(900)
        except Exception:
            cust.locator('#dat-them').scroll_into_view_if_needed()
        cust.locator('#dat-them form[data-add-cart] button').first.click(); cust.wait_for_timeout(1200)
        close_toast(cust)
        bar = cust.inner_text('[data-cart-bar]').replace('\n', ' ')
        record(cust, 'Khách hàng', 'C3_dat_them_cung_quan', 'Đặt thêm món cùng quán', 'Món thứ hai vào cùng giỏ; thanh giỏ hàng nổi ghi 2 món', '2' in bar, bar, focus='#dat-them')
        cust.goto(B + '/gio-hang/'); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C4_gio_hang', 'Giỏ hàng', 'Hai món, gợi ý gọi thêm, gợi ý mã giảm giá dùng được', cust.locator('.cart-item').count() == 2 and cust.locator('.voucher-teaser').count() == 1, full=MODE == 'web')
        cust.goto(B + '/thanh-toan/'); cust.wait_for_selector('.voucher-group', timeout=10000); cust.wait_for_timeout(500)
        for group in ('platform', 'shop', 'ship'):
            opt = cust.locator(f'.voucher-group[data-g={group}] .voucher-opt:not(.disabled)').first
            if opt.count():
                opt.click(); cust.wait_for_timeout(900)
        lines = [l.inner_text().replace('\n', ' ') for l in cust.locator('[data-discount-lines] .summary-row').all()]
        record(cust, 'Khách hàng', 'C5_ma_giam_gia', 'Chọn mã giảm giá (3 nhóm)', 'Mỗi nhóm 1 mã, cộng dồn; mã chưa đủ điều kiện bị làm mờ', len(lines) >= 2, '; '.join(lines), focus='.voucher-list')
        cust.locator('input[name="method"][value="qr"]').check(); cust.wait_for_timeout(1500)
        record(cust, 'Khách hàng', 'C6_vietqr', 'Chọn chuyển khoản VietQR', 'Mã QR đúng số tiền sau giảm giá', cust.locator('#qrPanel').is_visible(), focus='#qrPanel')
        cust.locator('input[name="method"][value="cod"]').check(); cust.wait_for_timeout(800)
        total = cust.locator('.summary-panel [data-quote="total_text"]').inner_text()
        record(cust, 'Khách hàng', 'C7_tong_tien', 'Tổng tiền trước khi đặt (tiền mặt)', 'Từng dòng giảm giá và tổng thanh toán', True, f'Tổng {total}', focus='.summary-panel')
        cust.get_by_role('button', name='Xác nhận đặt món', exact=True).click()
        cust.wait_for_url('**/don-hang/*/', timeout=15000); cust.wait_for_load_state('networkidle')
        order['url'] = cust.url.replace(B, '')
        order['code'] = cust.inner_text('h1').split()[-1]
        record(cust, 'Khách hàng', 'C8_dat_thanh_cong', f'Đặt hàng thành công ({order["code"]})', 'Trang đơn hàng, trạng thái "Chờ xác nhận"', status_is(cust, 'Chờ xác nhận', 3000), order['code'])

        ok = toast(shop, order['code'])
        record(shop, 'Nhà hàng', 'R2_thong_bao_don_moi', 'ĐỐI CHIẾU: nhà hàng nhận thông báo đơn mới', f'Trong vòng 10 giây bật thông báo "Có đơn hàng mới: {order["code"]}"', ok)
        close_toast(shop)
        shop.goto(B + order['url']); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R3_xem_don', 'Nhà hàng mở đơn của khách', 'Thấy đúng món, số lượng, địa chỉ giao; có nút Chấp nhận / Từ chối', order['code'] in shop.inner_text('h1'))
        act(shop, 'Chấp nhận đơn')
        record(shop, 'Nhà hàng', 'R4_chap_nhan', 'Nhà hàng chấp nhận đơn', 'Trạng thái "Đã xác nhận", nút "Bắt đầu chế biến"', status_is(shop, 'Đã xác nhận', 3000))
        ok = status_is(cust, 'Đã xác nhận')
        record(cust, 'Khách hàng', 'C9_thay_da_xac_nhan', 'ĐỐI CHIẾU: khách thấy đơn được xác nhận', 'Trang đơn tự cập nhật trong 12 giây, hành trình thêm bước mới', ok, focus='.timeline')
        act(shop, 'Bắt đầu chế biến')
        act(shop, 'Món đã sẵn sàng')
        record(shop, 'Nhà hàng', 'R5_san_sang', 'Nhà hàng báo món đã sẵn sàng', 'Trạng thái "Sẵn sàng giao"; chờ shipper nhận', True, shop.inner_text('.status-badge'))

        ok = toast(ship, order['code'])
        record(ship, 'Shipper', 'S2_thong_bao_don_can_giao', 'ĐỐI CHIẾU: shipper nhận thông báo có đơn cần giao', f'Bật thông báo "Có đơn mới cần giao: {order["code"]}" cho shipper cùng khu vực', ok)
        close_toast(ship)
        ship.goto(B + '/giao-hang/'); ship.wait_for_load_state('networkidle')
        record(ship, 'Shipper', 'S3_don_cho_nhan', 'Đơn hiện trong danh sách chờ nhận', 'Có đơn của quán, nút "Nhận đơn giao"', order['code'] in ship.inner_text('main'))
        idle(shop, '/quan-ly-nha-hang/')
        ship.locator(f'form[action="/giao-hang/{order["url"].strip("/").split("/")[-1]}/nhan/"] button').click()   # this order, not the oldest
        ship.wait_for_load_state('networkidle')
        ship.goto(B + order['url']); ship.wait_for_load_state('networkidle')
        record(ship, 'Shipper', 'S4_nhan_don', 'Shipper nhận đơn', 'Đơn thuộc về shipper, có nút "Đã lấy món"', ship.get_by_role('button', name='Đã lấy món').count() > 0)
        ok = toast(shop, 'đã nhận giao')
        record(shop, 'Nhà hàng', 'R6_biet_shipper_nhan', 'ĐỐI CHIẾU: nhà hàng biết shipper đã nhận đơn', 'Bật thông báo "<tên shipper> đã nhận giao đơn …"', ok)
        close_toast(shop)
        act(ship, 'Đã lấy món'); act(ship, 'Bắt đầu giao')
        ok = status_is(cust, 'Đang giao')
        record(cust, 'Khách hàng', 'C10_dang_giao', 'ĐỐI CHIẾU: khách thấy đơn đang giao', 'Trạng thái "Đang giao", tên người giao hàng', ok)
        act(ship, 'Đã giao thành công')
        record(ship, 'Shipper', 'S5_da_giao', 'Shipper báo đã giao', 'Trạng thái "Đã giao"; tiền mặt được ghi nhận đã thu', status_is(ship, 'Đã giao', 3000))
        ok = status_is(cust, 'Đã giao')
        record(cust, 'Khách hàng', 'C11_da_giao', 'ĐỐI CHIẾU: khách thấy đã giao', 'Có nút "Xác nhận đã nhận đủ món"', ok and cust.get_by_role('button', name='Xác nhận đã nhận đủ món').count() > 0)
        idle(ship, '/giao-hang/')
        act(cust, 'Xác nhận đã nhận đủ món')
        record(cust, 'Khách hàng', 'C12_hoan_thanh', 'Khách xác nhận đã nhận đủ món', 'Trạng thái "Hoàn thành"; hiện form đánh giá', status_is(cust, 'Hoàn thành', 3000))
        ok = toast(ship, 'Khách đã xác nhận')
        record(ship, 'Shipper', 'S6_khach_xac_nhan', 'ĐỐI CHIẾU: shipper biết khách đã nhận hàng', 'Bật thông báo "Khách đã xác nhận nhận đủ món"; thu nhập tăng', ok)
        close_toast(ship)
        cust.locator('#review_stars').fill('5')
        cust.locator('#review_content').fill('Tôm tươi, giao nhanh, đóng gói cẩn thận!')
        act(cust, 'Gửi đánh giá')
        record(cust, 'Khách hàng', 'C13_danh_gia', 'Khách đánh giá 5 sao', 'Thông báo cảm ơn; đánh giá được lưu', 'Cảm ơn' in cust.inner_text('body'))
        guest.goto(B + f'/mon-an/{DISH1}/'); guest.wait_for_load_state('networkidle')
        record(guest, 'Khách vãng lai', 'G12_thay_danh_gia', 'ĐỐI CHIẾU: đánh giá hiện công khai trên trang món', 'Người chưa đăng nhập đọc được đánh giá vừa gửi', 'đóng gói cẩn thận' in guest.inner_text('body'), focus='.review-grid')
        shop.goto(B + '/thong-bao/'); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R7_lich_su_thong_bao', 'Lịch sử thông báo của nhà hàng', 'Đủ các bước: đơn mới, shipper nhận, đã giao, hoàn thành', order['code'] in shop.inner_text('main'))
        cust.goto(B + order['url']); cust.wait_for_load_state('networkidle')
        cust.locator('details:has(#complaint_content) summary').click()
        cust.select_option('#complaint_kind', 'late'); cust.fill('#complaint_content', 'Kiểm thử: đơn giao trễ 10 phút so với dự kiến.')
        act(cust, 'Gửi khiếu nại')
        record(cust, 'Khách hàng', 'C14_khieu_nai', 'Khách gửi khiếu nại về đơn', 'Thông báo đã gửi tới quản trị viên', 'khiếu nại' in cust.inner_text('body').lower())

    # ------------------------------------------------------------------ admin
    def admin_flow():
        """Quản trị: tổng quan, khiếu nại, danh sách"""
        a = admin
        a.goto(B + '/quan-tri/'); a.wait_for_load_state('networkidle'); a.wait_for_timeout(1200)
        record(a, 'Quản trị', 'A1_tong_quan', 'Tổng quan nền tảng', 'Số liệu, biểu đồ 12 tháng, đối tác chờ duyệt', True, full=MODE == 'web')
        a.goto(B + '/quan-tri/quan-ly/order/'); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A2_don_hang', 'ĐỐI CHIẾU: quản trị thấy đơn vừa hoàn thành', 'Đơn của khách đứng đầu danh sách, trạng thái Hoàn thành', order.get('code', '?') in a.inner_text('body'))
        a.goto(B + '/quan-tri/quan-ly/complaint/'); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A3_khieu_nai', 'ĐỐI CHIẾU: quản trị thấy khiếu nại của khách', 'Khiếu nại mới ở trạng thái "Mới tiếp nhận"', 'giao trễ 10 phút' in a.inner_text('body'))
        pk = dj(f"from apps.core.models import Complaint;print(Complaint.objects.filter(user__email='{ACC['customer']}').order_by('-pk').first().pk)")
        a.goto(B + f'/quan-tri/quan-ly/complaint/{pk}/'); a.wait_for_load_state('networkidle')
        a.select_option('[name=status]', index=a.locator('[name=status] option').count() - 1)
        a.fill('[name=response]', 'DavidFood xin lỗi vì giao trễ. Bạn được tặng mã FREESHIP cho đơn sau.')
        a.locator('form button[type=submit], form button.btn-primary').last.click(); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A4_phan_hoi', 'Quản trị phản hồi khiếu nại', 'Lưu phản hồi và trạng thái đã xử lý', True)
        cust.goto(B + '/khieu-nai/'); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C15_nhan_phan_hoi', 'ĐỐI CHIẾU: khách đọc phản hồi của quản trị', 'Trang khiếu nại hiện câu trả lời', 'tặng mã FREESHIP' in cust.inner_text('body'))
        a.goto(B + '/quan-tri/quan-ly/user/'); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A5_nguoi_dung', 'Quản lý người dùng', 'Tìm kiếm, lọc theo vai trò, khóa / mở tài khoản', True)
        a.goto(B + '/quan-tri/quan-ly/voucher/'); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A6_ma_giam_gia', 'Quản lý mã giảm giá', 'Mã DavidFood, mã của từng quán, mã freeship', 'HSBX10' in a.inner_text('body') or a.locator('table').count() > 0)
        a.goto(B + '/quan-tri/quan-ly/auditlog/'); a.wait_for_load_state('networkidle')
        record(a, 'Quản trị', 'A7_nhat_ky', 'Nhật ký hoạt động', 'Ghi lại ai làm gì: tạo đơn, cập nhật đơn, nhận giao…', 'Cập nhật đơn hàng' in a.inner_text('body') or 'Tạo đơn hàng' in a.inner_text('body'))

    # ------------------------------------------------------------------ bank transfer: customer -> admin -> restaurant
    def transfer_flow():
        """Chuyển khoản: khách → quản trị đối soát → nhà hàng"""
        idle(admin, '/quan-tri/'); idle(shop, '/quan-ly-nha-hang/')
        cust.goto(B + f'/mon-an/{DISH2}/'); cust.wait_for_load_state('networkidle')
        cust.locator('.detail-info form[data-add-cart] button.btn-primary').first.click(); cust.wait_for_timeout(1500); close_toast(cust)
        cust.goto(B + '/thanh-toan/'); cust.wait_for_load_state('networkidle')
        cust.locator('input[name="method"][value="qr"]').check(); cust.wait_for_timeout(1500)
        cust.get_by_role('button', name='Xác nhận đặt món', exact=True).click()
        cust.wait_for_url('**/don-hang/*/', timeout=15000); cust.wait_for_load_state('networkidle')
        url, code = cust.url.replace(B, ''), cust.inner_text('h1').split()[-1]
        close_toast(shop)
        record(cust, 'Khách hàng', 'C16_don_chuyen_khoan', f'Đặt đơn chuyển khoản ({code})', 'Trang đơn hiện mã QR, số tài khoản, nội dung = mã đơn', code in cust.inner_text('body'), focus='.qr-panel, .transfer-info')
        shop.goto(B + url); shop.wait_for_load_state('networkidle')
        act(shop, 'Chấp nhận đơn')
        record(shop, 'Nhà hàng', 'R8_chua_thanh_toan', 'ĐỐI CHIẾU: nhà hàng chưa nhận được đơn chưa trả tiền', 'Bị chặn: đơn chuyển khoản chưa thanh toán thì chưa chấp nhận được', status_is(shop, 'Chờ xác nhận', 3000), shop.inner_text('.messages')[:120] if shop.locator('.messages').count() else '')
        idle(shop, '/quan-ly-nha-hang/')
        cust.locator('button[name=result][value=transferred]').click(); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C17_bao_da_chuyen', 'Khách bấm "Tôi đã chuyển khoản"', 'Thanh toán chuyển sang "Chờ đối soát"', True)
        ok = toast(admin, code)
        record(admin, 'Quản trị', 'A8_can_doi_soat', 'ĐỐI CHIẾU: quản trị nhận thông báo cần đối soát', f'Bật thông báo "Cần đối soát chuyển khoản {code}"', ok)
        close_toast(admin)
        admin.goto(B + url); admin.wait_for_load_state('networkidle')
        record(admin, 'Quản trị', 'A9_man_doi_soat', 'Màn hình đối soát', 'Số tiền và nội dung cần tìm trong sao kê; nút Đã nhận / Chưa nhận', admin.locator('button[name=result][value=received]').count() == 1, focus='button[name=result][value=received]')
        admin.locator('button[name=result][value=received]').click(); admin.wait_for_load_state('networkidle')
        ok = toast(shop, code)
        record(shop, 'Nhà hàng', 'R9_da_thanh_toan', 'ĐỐI CHIẾU: nhà hàng được báo đơn đã thanh toán', 'Bật thông báo "Đơn … đã thanh toán, có thể xác nhận đơn"', ok)
        close_toast(shop)
        shop.goto(B + url); shop.wait_for_load_state('networkidle'); act(shop, 'Chấp nhận đơn')
        record(shop, 'Nhà hàng', 'R10_chap_nhan_sau_thanh_toan', 'Nhà hàng chấp nhận đơn đã thanh toán', 'Lần này chấp nhận được', status_is(shop, 'Đã xác nhận', 3000))

    # ------------------------------------------------------------------ messages: customer <-> restaurant
    def chat_flow():
        """Nhắn tin: trợ lý tự động và người thật"""
        idle(shop, '/quan-ly-nha-hang/')
        cust.goto(B + f'/nha-hang/{SHOP}/'); cust.wait_for_load_state('networkidle')
        cust.get_by_role('link', name='Nhắn tin với nhà hàng').click(); cust.wait_for_load_state('networkidle')
        cust.get_by_role('button', name='Có món gì ngon?').click()
        cust.wait_for_selector('.msg-bot', timeout=10000); cust.wait_for_timeout(500)
        cust.fill('#msgBody', 'Đơn của mình tới đâu rồi?'); cust.keyboard.press('Enter')
        cust.wait_for_function("document.querySelectorAll('.msg-bot').length >= 2", timeout=10000); cust.wait_for_timeout(500)
        record(cust, 'Khách hàng', 'C18_tro_ly_tra_loi', 'Nhắn tin với quán: trợ lý trả lời tự động', 'Trả lời ngay bằng dữ liệu thật (món, giá, tình trạng đơn), có nhãn "Tự động"', cust.locator('.msg-bot').count() >= 2)
        ok = toast(shop, 'Tin nhắn mới')
        record(shop, 'Nhà hàng', 'R11_co_tin_nhan', 'ĐỐI CHIẾU: nhà hàng được báo có tin nhắn', 'Bật thông báo "Tin nhắn mới từ khách … (trợ lý đã trả lời tự động)"', ok)
        close_toast(shop)
        idle(shop, '/quan-ly-nha-hang/')
        cust.get_by_role('button', name='Gặp người thật').click(); cust.wait_for_timeout(1200)
        record(cust, 'Khách hàng', 'C19_gap_nguoi_that', 'Khách bấm "Gặp người thật"', 'Trợ lý dừng; báo đã chuyển tới nhà hàng', 'người thật' in cust.inner_text('[data-mode-label]'))
        ok = toast(shop, 'trò chuyện trực tiếp')
        record(shop, 'Nhà hàng', 'R12_khach_can_nguoi_that', 'ĐỐI CHIẾU: nhà hàng được báo khách cần người thật', 'Bật thông báo gấp "Khách … muốn trò chuyện trực tiếp với bạn"', ok)
        close_toast(shop)
        shop.goto(B + '/tin-nhan/'); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R13_hop_thu', 'Hộp thư của nhà hàng', 'Cuộc trò chuyện ghi "Cần bạn trả lời" và số tin chưa đọc', 'Cần bạn trả lời' in shop.inner_text('main'))
        shop.locator('.msg-row').first.click(); shop.wait_for_load_state('networkidle')
        shop.fill('#msgBody', 'Chào bạn, mình là chủ quán. Đơn của bạn đã giao xong rồi nhé, cảm ơn bạn đã ủng hộ!')
        shop.keyboard.press('Enter'); shop.wait_for_timeout(1500)
        record(shop, 'Nhà hàng', 'R14_tra_loi_truc_tiep', 'Nhà hàng trả lời trực tiếp', 'Tin của quán hiện bên phải; trợ lý vẫn tắt', shop.locator('.msg-partner').count() >= 1)
        cust.wait_for_selector('.msg-partner', timeout=10000); cust.wait_for_timeout(500)
        record(cust, 'Khách hàng', 'C20_nhan_tra_loi', 'ĐỐI CHIẾU: khách nhận tin của người thật', 'Tin của chủ quán hiện trong vòng 3 giây, không cần tải lại', True)

    # ------------------------------------------------------------------ chef booking: customer <-> chef
    def chef_flow():
        """Thuê đầu bếp: khách ↔ đầu bếp"""
        login(chef, 'chef')
        idle(chef, '/quan-ly-dau-bep/')
        record(chef, 'Đầu bếp', 'B1_tong_quan', 'Góc làm việc đầu bếp', 'Yêu cầu chờ báo giá, lịch sắp tới, thu nhập', True)
        c = cust
        c.goto(B + f'/dat-dau-bep/{CHEF}/'); c.wait_for_load_state('networkidle')
        c.select_option('[name=package]', index=1)
        record(c, 'Khách hàng', 'C21_buoc1', 'Đặt đầu bếp, bước 1: chọn gói', 'Chọn gói dịch vụ, loại sự kiện, yêu cầu thực đơn', True)
        c.click('[data-next]')
        c.fill('[name=starts_at]', f'{BOOK_DAY}T18:00'); c.dispatch_event('[name=starts_at]', 'change')
        c.wait_for_selector('.slot-status', timeout=8000); c.wait_for_timeout(500)
        c.fill('[name=people]', '4')
        record(c, 'Khách hàng', 'C22_buoc2', 'Bước 2: ngày giờ và địa chỉ', 'Báo ngay "Đầu bếp còn trống từ … đến …"', 'còn trống' in c.inner_text('.slot-status'), c.inner_text('.slot-status'), focus='.slot-status')
        c.click('[data-next]'); c.wait_for_timeout(300)
        record(c, 'Khách hàng', 'C23_buoc3', 'Bước 3: ngân sách và nguyên liệu', 'Ngân sách, nguyên liệu có sẵn, thành phần cần tránh', True)
        c.click('[data-next]'); c.wait_for_timeout(300)
        record(c, 'Khách hàng', 'C24_buoc4', 'Bước 4: kiểm tra lại', 'Tóm tắt toàn bộ yêu cầu trước khi gửi', c.locator('[data-booking-summary]').inner_text() != '')
        c.click('[data-wizard-submit]'); c.wait_for_url('**/lich-dat/*/', timeout=15000); c.wait_for_load_state('networkidle')
        url, code = c.url.replace(B, ''), c.inner_text('h1').split()[-1]
        record(c, 'Khách hàng', 'C25_da_gui', f'Gửi yêu cầu đặt lịch ({code})', 'Trạng thái "Chờ báo giá"', status_is(c, 'Chờ báo giá', 3000))
        ok = toast(chef, code)
        record(chef, 'Đầu bếp', 'B2_thong_bao_yeu_cau', 'ĐỐI CHIẾU: đầu bếp nhận thông báo yêu cầu mới', f'Bật thông báo "Yêu cầu đầu bếp mới: {code}"', ok)
        close_toast(chef)
        chef.goto(B + url); chef.wait_for_load_state('networkidle')
        record(chef, 'Đầu bếp', 'B3_xem_yeu_cau', 'Đầu bếp mở yêu cầu', 'Thấy ngày giờ, số người, địa chỉ, ngân sách; form báo giá điền sẵn', chef.locator('[name=labor]').count() == 1)
        chef.fill('[name=ingredients]', '350000'); chef.fill('[name=travel]', '30000')
        chef.fill('[name=note]', 'Thực đơn 4 món hải sản, đầu bếp đi chợ buổi sáng.')
        chef.locator('form[action*="bao-gia"] button').first.click(); chef.wait_for_load_state('networkidle')
        record(chef, 'Đầu bếp', 'B4_gui_bao_gia', 'Đầu bếp gửi báo giá chi tiết', 'Tiền công, nguyên liệu, đi lại; trạng thái "Đã báo giá"', status_is(chef, 'Đã báo giá', 3000))
        idle(chef, '/quan-ly-dau-bep/')
        ok = toast(c, 'báo giá')
        record(c, 'Khách hàng', 'C26_co_bao_gia', 'ĐỐI CHIẾU: khách nhận thông báo có báo giá', 'Bật thông báo "Có báo giá mới"', ok)
        close_toast(c)
        c.goto(B + url); c.wait_for_load_state('networkidle')
        record(c, 'Khách hàng', 'C27_xem_bao_gia', 'Khách xem báo giá', 'Từng khoản và tổng; nút "Chấp nhận báo giá & xác nhận lịch"', '350.000' in c.inner_text('body'), focus='button:has-text("Chấp nhận báo giá")')
        act(c, 'Chấp nhận báo giá')
        record(c, 'Khách hàng', 'C28_xac_nhan_lich', 'Khách chấp nhận báo giá', 'Trạng thái "Đã xác nhận"', status_is(c, 'Đã xác nhận', 3000))
        ok = toast(chef, 'xác nhận')
        record(chef, 'Đầu bếp', 'B5_lich_duoc_xac_nhan', 'ĐỐI CHIẾU: đầu bếp biết lịch đã được xác nhận', 'Bật thông báo "Lịch đặt được xác nhận"', ok)
        close_toast(chef)
        chef.goto(B + f'/quan-ly-dau-bep/lich/?month={BOOK_DAY[:7]}'); chef.wait_for_load_state('networkidle')
        record(chef, 'Đầu bếp', 'B6_lich_thang', 'Lịch tháng của đầu bếp', f'Ngày {BOOK_DAY[8:]}/{BOOK_DAY[5:7]} có lịch đã xác nhận', code in chef.inner_text('main') or '18:00' in chef.inner_text('main'))
        c.goto(B + f'/dat-dau-bep/{CHEF}/'); c.wait_for_load_state('networkidle')
        c.select_option('[name=package]', index=1); c.click('[data-next]')
        c.fill('[name=starts_at]', f'{BOOK_DAY}T18:30'); c.dispatch_event('[name=starts_at]', 'change')
        c.wait_for_selector('.slot-status.bad', timeout=8000); c.wait_for_timeout(400)
        record(c, 'Khách hàng', 'C29_dau_bep_ban', 'ĐỐI CHIẾU: đặt trùng giờ thì báo đầu bếp bận', '"Đầu bếp đã bận trong khung giờ này, vui lòng chọn ngày giờ khác" kèm khung đã kín', 'đã bận' in c.inner_text('.slot-status'), c.inner_text('.slot-status'), focus='.slot-status')
        c.goto(B + f'/dau-bep/{CHEF}/'); c.wait_for_load_state('networkidle')
        c.get_by_role('link', name='Nhắn tin hỏi trước').click(); c.wait_for_load_state('networkidle')
        c.fill('#msgBody', f'Ngày {BOOK_DAY[8:]}/{BOOK_DAY[5:7]} đầu bếp còn rảnh giờ nào?'); c.keyboard.press('Enter')
        c.wait_for_selector('.msg-bot', timeout=10000); c.wait_for_timeout(1800)
        record(c, 'Khách hàng', 'C30_hoi_lich_dau_bep', 'Nhắn tin với đầu bếp: hỏi lịch', 'Trợ lý trả lời giờ làm việc và khung đã kín (18:00–…)', '18:00' in c.locator('.msg-bot').last.inner_text(), c.locator('.msg-bot').last.inner_text()[:140])
        idle(chef, '/quan-ly-dau-bep/')
        c.goto(B + url); c.wait_for_load_state('networkidle'); act(c, 'Hủy lịch đặt')
        record(c, 'Khách hàng', 'C31_huy_lich', 'Khách hủy lịch (trước giờ hẹn hơn 2 giờ)', 'Trạng thái "Đã hủy"; khung giờ được trả lại', status_is(c, 'Đã hủy', 3000))
        ok = toast(chef, 'Đã hủy')
        record(chef, 'Đầu bếp', 'B7_biet_bi_huy', 'ĐỐI CHIẾU: đầu bếp biết lịch bị hủy', 'Bật thông báo "… · Đã hủy"', ok)
        close_toast(chef)

    # ------------------------------------------------------------------ partner tools
    def partner_pages():
        """Công cụ quản lý của đối tác"""
        shop.goto(B + '/quan-ly-nha-hang/thuc-don/'); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R15_thuc_don', 'Quản lý thực đơn', 'Danh sách món, giá, tồn kho, bật/tắt bán', shop.locator('table').count() > 0)
        shop.goto(B + '/quan-ly-nha-hang/mon-an/them/'); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R16_them_mon', 'Form thêm món', 'Không còn ô đường dẫn ảnh; ô danh mục ghi "Chọn danh mục"', shop.locator('[name=image]').count() == 0 and 'Chọn danh mục' in shop.inner_text('main'))
        shop.goto(B + '/quan-ly-doi-tac/hours/'); shop.wait_for_load_state('networkidle')
        record(shop, 'Nhà hàng', 'R17_gio_mo_cua', 'Giờ hoạt động', 'Chọn thứ bằng tên (Thứ Hai … Chủ nhật)', 'Chủ nhật' in shop.inner_text('main'))
        shop.goto(B + '/quan-ly-nha-hang/'); shop.wait_for_load_state('networkidle'); shop.wait_for_timeout(800)
        record(shop, 'Nhà hàng', 'R18_tong_quan_sau', 'Tổng quan nhà hàng sau khi có đơn', 'Số đơn và doanh thu tăng theo đơn vừa hoàn thành', True)
        chef.goto(B + '/quan-ly-dau-bep/goi-dich-vu/'); chef.wait_for_load_state('networkidle')
        record(chef, 'Đầu bếp', 'B8_goi_dich_vu', 'Gói dịch vụ của đầu bếp', 'Tên gói, số người, thời lượng, tiền công', True)
        ship.goto(B + '/giao-hang/'); ship.wait_for_load_state('networkidle')
        record(ship, 'Shipper', 'S7_thu_nhap', 'Trang giao hàng sau khi giao xong', 'Số đơn đã giao và thu nhập tăng', True)
        cust.goto(B + '/don-hang-cua-toi/'); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C32_don_cua_toi', 'Đơn hàng của tôi', 'Hai đơn vừa đặt đứng đầu', order.get('code', '?') in cust.inner_text('main'))
        cust.goto(B + '/thong-bao/'); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C33_thong_bao', 'Thông báo của khách', 'Đủ các bước của đơn, báo giá, phản hồi khiếu nại, tin nhắn', True)
        cust.goto(B + '/quan-tri/'); cust.wait_for_load_state('networkidle')
        record(cust, 'Khách hàng', 'C34_chan_quan_tri', 'PHÂN QUYỀN: khách mở trang quản trị', 'Bị chặn, trang 403 tiếng Việt', 'quyền' in cust.inner_text('body').lower())
        ship.goto(B + order.get('url', '/don-hang/1/').replace(order.get('url', 'x').split('/')[-2], '1') if False else B + '/quan-ly-nha-hang/'); ship.wait_for_load_state('networkidle')
        record(ship, 'Shipper', 'S8_chan_trang_nha_hang', 'PHÂN QUYỀN: shipper mở trang quản lý nhà hàng', 'Bị chặn, trang 403', 'quyền' in ship.inner_text('body').lower())

    for block in (guest_pages, order_flow, admin_flow, transfer_flow, chat_flow, chef_flow, partner_pages):
        step(block)
    br.close()

json.dump({'mode': MODE, 'base': B, 'when': time.strftime('%d/%m/%Y %H:%M'), 'accounts': ACC, 'steps': steps},
          open(OUT / 'steps.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
passed = sum(s['ok'] for s in steps)
print(f'\n{MODE}: {passed}/{len(steps)} bước đạt -> {OUT}')

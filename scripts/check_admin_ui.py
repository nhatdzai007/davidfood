"""Read-only browser checks and screenshots for the live admin workspace."""
import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.runtime/browsers'))
OUT = ROOT / 'docs/screenshots'
OUT.mkdir(parents=True, exist_ok=True)
BASE = 'http://127.0.0.1:8000'
results = []
errors = []

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 960}, device_scale_factor=1)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE + '/tai-khoan/dang-nhap/')
    page.locator('#id_username').fill('admin@davidfood.local')
    page.locator('#id_password').fill('Demo@123456')
    page.get_by_role('button', name='Đăng nhập', exact=True).click()
    page.wait_for_url('**/tai-khoan/')
    routes = ['/quan-tri/', '/quan-tri/quan-ly/booking/', '/quan-tri/quan-ly/order/',
              '/quan-tri/quan-ly/user/', '/quan-tri/quan-ly/dish/', '/quan-tri/quan-ly/chef/',
              '/quan-tri/quan-ly/complaint/', '/quan-tri/quan-ly/category/them/']
    for route in routes:
        for width in [360, 390, 768, 1024, 1440, 1920]:
            page.set_viewport_size({'width': width, 'height': 960})
            response = page.goto(BASE + route, wait_until='networkidle')
            expect(page.locator('.admin-main h1')).to_be_visible()
            measurement = page.evaluate('({width: innerWidth, scroll: document.documentElement.scrollWidth})')
            assert measurement['scroll'] <= width, (route, measurement)
            assert response.status == 200, (route, response.status)
            results.append({'route': route, 'width': width, 'status': response.status, 'overflow': False})
            if route in routes[:2] and width in [390, 1440]:
                name = 'admin-dashboard' if route == routes[0] else 'admin-bookings'
                size = 'mobile' if width == 390 else 'desktop'
                page.screenshot(path=str(OUT / f'{name}-{size}.png'), full_page=True)
            if route == routes[0] and width == 1440:
                assert page.evaluate("Object.keys(Chart.instances).length") == 2
                expect(page.locator('.admin-donut-legend strong').nth(1)).not_to_be_empty()
    page.set_viewport_size({'width': 1440, 'height': 960})
    page.goto(BASE + routes[1])
    booking_detail = page.locator('.admin-table tbody .admin-row-action').first.get_attribute('href')
    page.goto(BASE + routes[2])
    order_detail = page.locator('.admin-table tbody .admin-row-action').first.get_attribute('href')
    for route in [booking_detail, order_detail]:
        for width in [390, 1440]:
            page.set_viewport_size({'width': width, 'height': 960})
            response = page.goto(BASE + route, wait_until='networkidle')
            expect(page.locator('.admin-detail-content')).to_be_visible()
            measurement = page.evaluate('({width: innerWidth, scroll: document.documentElement.scrollWidth})')
            assert measurement['scroll'] <= width, (route, measurement)
            assert response.status == 200
            expect(page.locator('.admin-nav-link[aria-current="page"]')).to_be_visible() if width == 1440 else None
            results.append({'route': route, 'width': width, 'status': response.status, 'overflow': False})
    page.set_viewport_size({'width': 1440, 'height': 960})
    page.goto(BASE + routes[1])
    expect(page.locator('.admin-nav-link[aria-current="page"]')).to_have_text('Lịch thuê đầu bếp')
    expect(page.locator('.admin-table tbody tr').first).to_contain_text('Giờ Việt Nam')
    expect(page.locator('.admin-money').first).to_contain_text('đ')
    page.get_by_role('combobox', name='Lọc trạng thái').select_option('confirmed')
    page.get_by_role('button', name='Tìm kiếm', exact=True).click()
    expect(page.locator('.admin-badge.confirmed').first).to_be_visible()
    assert page.locator('.admin-table tbody tr').count() == page.locator('.admin-badge.confirmed').count()
    page.get_by_role('link', name='Xóa bộ lọc', exact=True).click()
    page.get_by_role('textbox', name='Tìm kiếm dữ liệu').fill('DBDEMO')
    page.get_by_role('button', name='Tìm kiếm', exact=True).click()
    next_link = page.locator('.pagination-wrap a').last
    next_link.click()
    assert 'q=DBDEMO' in page.url and 'page=2' in page.url, page.url
    page.get_by_role('textbox', name='Tìm kiếm dữ liệu').fill('no-matching-admin-record-xyz')
    page.get_by_role('button', name='Tìm kiếm', exact=True).click()
    expect(page.get_by_role('heading', name='Chưa có dữ liệu phù hợp')).to_be_visible()
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(BASE + routes[1])
    toggle = page.get_by_role('button', name='Mở menu quản trị')
    toggle.click()
    expect(toggle).to_have_attribute('aria-expanded', 'true')
    expect(page.get_by_role('navigation').locator('a[aria-current="page"]')).to_be_visible()
    page.keyboard.press('Escape')
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    expect(toggle).to_be_focused()
    toggle.click()
    page.locator('.admin-backdrop').click(position={'x': 350, 'y': 400})
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    toggle.click()
    page.locator('.admin-navigation summary').filter(has_text='Cộng đồng').click()
    page.locator('.admin-navigation').get_by_role('link', name='Người dùng', exact=True).click()
    expect(page.locator('h1')).to_have_text('Người dùng')
    expect(page.locator('[data-admin-toggle]')).to_have_attribute('aria-expanded', 'false')
    assert not errors, errors
    browser.close()

report = {'checks': len(results), 'failed': 0, 'console_errors': errors, 'interaction_checks': ['Charts rendered', 'Active navigation', 'Localized dates and money', 'Status filter', 'Search and pagination', 'Empty state', 'Mobile menu, Escape, focus return, backdrop and navigation'], 'viewports': results}
(ROOT / 'docs/ADMIN_UI_RESULTS.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'checks': len(results), 'failed': 0, 'interaction_checks': len(report['interaction_checks'])}))

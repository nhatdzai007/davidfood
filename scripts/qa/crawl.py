"""QA crawler: logs in as each role, follows every same-origin GET link (with sampling), checks each page at
desktop and mobile width. Read-only: links that change data on GET are skipped."""
import json, re, sys, os
from collections import defaultdict, deque
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

B = 'http://127.0.0.1:8096'
OUT = os.path.dirname(os.path.abspath(__file__))
ROLES = ['guest', 'customer', 'restaurant', 'chef', 'shipper', 'admin']
START = {'guest': ['/', '/mon-an/', '/nha-hang/', '/dau-bep/', '/khuyen-mai/', '/goi-y-mon-an/', '/gioi-thieu/',
                   '/ban-do-quanh-day/', '/tai-khoan/dang-nhap/', '/tai-khoan/dang-ky/', '/tai-khoan/quen-mat-khau/',
                   '/nguon-anh/', '/ung-dung/', '/ngoai-tuyen/'],
         'customer': ['/tai-khoan/', '/gio-hang/', '/thanh-toan/', '/don-hang-cua-toi/', '/lich-dat-dau-bep/', '/yeu-thich/',
                      '/lich-su-thanh-toan/', '/khieu-nai/', '/thong-bao/', '/goi-y-mon-an/'],
         'restaurant': ['/tai-khoan/', '/quan-ly-nha-hang/', '/quan-ly-nha-hang/thuc-don/', '/quan-ly-nha-hang/ho-so/',
                        '/quan-ly-nha-hang/mon-an/them/', '/quan-ly-doi-tac/hours/', '/quan-ly-doi-tac/options/', '/don-hang-cua-toi/', '/thong-bao/'],
         'chef': ['/tai-khoan/', '/quan-ly-dau-bep/', '/quan-ly-dau-bep/ho-so/', '/quan-ly-dau-bep/goi-dich-vu/', '/quan-ly-dau-bep/lich/',
                  '/quan-ly-doi-tac/availability/', '/lich-dat-dau-bep/', '/thong-bao/'],
         'shipper': ['/tai-khoan/', '/giao-hang/', '/don-hang-cua-toi/', '/thong-bao/'],
         'admin': ['/tai-khoan/', '/quan-tri/', '/thong-bao/']}
SKIP = re.compile(r'dang-xuat|/xoa/|/doc/|doc-tat-ca|/nhan/|san-sang|da-den|cap-nhat|/them/\d|yeu-thich/\d|dat-giong|dat-lai/'
                  r'|/api/|\.pdf|\.apk|/xuat|django-admin|/static/|/media/|xac-thuc-email/|phan-hoi/|/doi-ngay/|sw\.js|manifest'
                  r'|/doi-tac/\d+/$|/bao-gia/|/xac-nhan/|/danh-gia/|/khieu-nai/$(?<=\d/khieu-nai/)')
ARTIFACT = re.compile(r'\bNone\b|\{\{|\{%|\bNaN\b|\bundefined\b|\[object |Traceback|TemplateSyntax|\bnan\b')
LIMIT = {'guest': 90, 'customer': 110, 'restaurant': 90, 'chef': 90, 'shipper': 60, 'admin': 200}

PAGE_JS = r"""() => {
  const W = innerWidth, out = {};
  out.title = document.title;
  out.overflow = document.documentElement.scrollWidth - W;
  const wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.right <= W + 2) continue;
    let p = el.parentElement, scroll = false;
    while (p && p !== document.body) { const s = getComputedStyle(p); if (/(auto|scroll|hidden)/.test(s.overflowX)) { scroll = true; break; } p = p.parentElement; }
    if (scroll || getComputedStyle(el).position === 'fixed') continue;
    wide.push((el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '')) + ' +' + Math.round(r.right - W));
    if (wide.length > 4) break;
  }
  out.wide = wide;
  out.broken = [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.getAttribute('src')).map(i => i.getAttribute('src')).slice(0, 5);
  out.noalt = [...document.images].filter(i => !i.hasAttribute('alt')).length;
  out.emptyButtons = [...document.querySelectorAll('a[href], button')].filter(e => e.offsetParent && !e.innerText.trim() && !e.getAttribute('aria-label') && !e.getAttribute('title') && !e.querySelector('img[alt]:not([alt=""])')).map(e => e.outerHTML.slice(0, 90)).slice(0, 3);
  out.text = document.body.innerText;
  out.links = [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'));
  out.h1 = document.querySelectorAll('h1').length;
  out.dupIds = (() => { const c = {}; document.querySelectorAll('[id]').forEach(e => c[e.id] = (c[e.id] || 0) + 1); return Object.keys(c).filter(k => c[k] > 1).slice(0, 5); })();
  return out;
}"""


def pattern(path):
    p = re.sub(r'/\d+/', '/{id}/', path)
    for prefix in ('/mon-an/', '/nha-hang/', '/dau-bep/', '/dat-dau-bep/'):
        if p.startswith(prefix) and p != prefix and '?' not in p:
            return prefix + '{slug}/'
    return p.split('?')[0] + ('?q' if '?' in p else '')


def login(page, role):
    page.goto(B + '/tai-khoan/dang-nhap/')
    page.fill('input[name=username]', f'{role}@davidfood.local')
    page.fill('input[name=password]', 'Demo@123456')
    page.click('form button.btn-primary')
    page.wait_for_load_state('networkidle')
    assert 'dang-nhap' not in page.url, f'login failed for {role}: {page.url}'


def visit(page, url, events):
    events.clear()
    try:
        resp = page.goto(B + url, wait_until='networkidle', timeout=30000)
    except Exception as e:
        return {'url': url, 'status': 'timeout', 'error': str(e)[:200]}
    page.evaluate('window.scrollTo(0, document.body.scrollHeight)'); page.wait_for_timeout(250)
    page.evaluate('window.scrollTo(0, 0)')
    info = page.evaluate(PAGE_JS)
    arts = sorted(set(m.group(0) for m in ARTIFACT.finditer(info['text'])))
    res = {'url': url, 'final': page.url.replace(B, ''), 'status': resp.status if resp else None, 'title': info['title'],
           'overflow': info['overflow'], 'wide': info['wide'], 'broken': info['broken'], 'noalt': info['noalt'],
           'empty_buttons': info['emptyButtons'], 'artifacts': arts, 'h1': info['h1'], 'dup_ids': info['dupIds'],
           'console': [e for e in events if e][:6]}
    if arts:
        res['artifact_ctx'] = [info['text'][max(0, m.start() - 60):m.end() + 40].replace('\n', ' | ') for m in ARTIFACT.finditer(info['text'])][:3]
    return res, info['links']


def run_role(p, role):
    br = p.chromium.launch()
    results = {'desktop': [], 'mobile': []}
    ctx = br.new_context(viewport={'width': 1366, 'height': 900}, locale='vi-VN')
    page = ctx.new_page(); events = []
    page.on('console', lambda m: m.type == 'error' and events.append('console: ' + m.text[:200]))
    page.on('pageerror', lambda e: events.append('pageerror: ' + str(e)[:200]))
    page.on('response', lambda r: r.status >= 400 and r.url.startswith(B) and events.append(f'http {r.status}: {r.url.replace(B, "")}'))
    if role != 'guest':
        login(page, role)
    seen, per_pattern, queue, order = set(), defaultdict(int), deque(START[role]), []
    while queue and len(order) < LIMIT[role]:
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        pat = pattern(url)
        if per_pattern[pat] >= (2 if '{' in pat or '?' in pat else 1):
            continue
        per_pattern[pat] += 1
        out = visit(page, url, events)
        if isinstance(out, dict):
            results['desktop'].append(out); continue
        res, links = out
        results['desktop'].append(res); order.append(url)
        if role != 'guest' and 'dang-nhap' in res['final']:
            login(page, role)
        for href in links:
            if not href or href.startswith(('#', 'mailto:', 'tel:', 'javascript:', 'intent:', 'zalo')):
                continue
            full = urljoin(B + url, href)
            if not full.startswith(B):
                continue
            path = full[len(B):].split('#')[0]
            if SKIP.search(path) or (role != 'guest' and path.startswith('/tai-khoan/dang-')):
                continue
            if path not in seen:
                queue.append(path)
    page.screenshot(path=f'{OUT}/shots/{role}-last.png')
    ctx.close()
    # mobile pass over the same pages
    mctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2, locale='vi-VN')
    page = mctx.new_page(); events = []
    page.on('console', lambda m: m.type == 'error' and events.append('console: ' + m.text[:200]))
    page.on('pageerror', lambda e: events.append('pageerror: ' + str(e)[:200]))
    page.on('response', lambda r: r.status >= 400 and r.url.startswith(B) and events.append(f'http {r.status}: {r.url.replace(B, "")}'))
    if role != 'guest':
        login(page, role)
    for i, url in enumerate(order):
        out = visit(page, url, events)
        res = out if isinstance(out, dict) else out[0]
        results['mobile'].append(res)
        safe = re.sub(r'[^a-z0-9]+', '_', url.lower()).strip('_') or 'home'
        page.screenshot(path=f'{OUT}/shots/{role}/m_{i:03d}_{safe[:50]}.png')
    br.close()
    return results


if __name__ == '__main__':
    roles = sys.argv[1:] or ROLES
    with sync_playwright() as p:
        for role in roles:
            os.makedirs(f'{OUT}/shots/{role}', exist_ok=True)
            r = run_role(p, role)
            json.dump(r, open(f'{OUT}/crawl_{role}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            d, m = r['desktop'], r['mobile']
            bad = lambda xs: [x for x in xs if x.get('status') != 200 or x.get('console') or x.get('broken') or x.get('artifacts') or (x.get('overflow') or 0) > 1]
            print(role, 'pages', len(d), 'desktop issues', len(bad(d)), 'mobile issues', len(bad(m)), flush=True)

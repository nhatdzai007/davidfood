import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.runtime/browsers'))
OUT = ROOT / 'docs/screenshots'
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1366, 'height': 900})
    page.goto('http://127.0.0.1:8000/', wait_until='networkidle')
    page.screenshot(path=str(OUT / 'home-desktop.png'), full_page=True)
    print(json.dumps({'title': page.title(), 'images': page.locator('img').count(), 'broken': page.locator('img').evaluate_all('(imgs)=>imgs.filter(i=>!i.complete || i.naturalWidth===0).map(i=>i.src)')}))
    results = []
    for width in [360, 375, 390, 768, 1024, 1366, 1920]:
        page.set_viewport_size({'width': width, 'height': 900})
        page.reload(wait_until='networkidle')
        measurement = page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
        results.append(measurement)
        if width == 390:
            page.screenshot(path=str(OUT / 'home-mobile.png'), full_page=True)
    print(json.dumps(results))
    browser.close()

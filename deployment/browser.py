from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import sys
origin = 'https://app.climatefrontiers.net' if '--public' in sys.argv else 'http://127.0.0.1:8080'
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    problems = set()
    def response(r):
        u = urlsplit(r.url)
        if r.status >= 400:
            problems.add((r.status, u.hostname, u.path[:95]))
    page.on('response', response)
    page.on('requestfailed', lambda r: problems.add((r.failure, urlsplit(r.url).hostname)))
    page.on('console', lambda m: print(m.text.split('?')[0][:90]) if 'Google Maps JavaScript API error' in m.text else None)
    page.on('pageerror', lambda e: print('JS error', str(e).split('?')[0][:110]))
    page.goto(origin + '/demo/map/', wait_until='domcontentloaded', timeout=60000)
    page.wait_for_timeout(9000)
    print(page.title(), page.locator('.leaflet-container').count(), 'maps')
    print(page.locator('img.leaflet-tile').evaluate_all('els=>els.reduce((a,e)=>{let h=new URL(e.src).host;if(e.naturalWidth>0)a[h]=(a[h]||0)+1;return a},{})'))
    print(list(problems)[:5])
    print('external failures',set(row[:2] for row in problems if row[1]!=urlsplit(origin).hostname))
    print(page.locator('body').inner_text()[:210])
    browser.close()

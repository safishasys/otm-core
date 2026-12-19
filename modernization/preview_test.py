import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

origin = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8081'
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={'width': width, 'height': 800})
        assert page.goto(origin, wait_until='domcontentloaded').ok
        button = page.get_by_role('link', name='Explore Map', exact=True)
        page.screenshot(path=str(Path('tmp/vps-baseline') / ('preview%d.png' % width)))
        assert button.is_visible() and button.get_attribute('href') == '/demo/map/'
        box = button.bounding_box()
        assert box['x'] >= 0 and box['x'] + box['width'] <= width
        assert 0 <= box['y'] < 750
        button.click(timeout=8000)
        assert page.url == origin + '/demo/map/'
        assert page.get_by_text('Explore Map', exact=True).count()
        print(width, page.title())
    browser.close()

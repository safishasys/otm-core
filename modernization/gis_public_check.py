"""Read-only checks for the production restoration release."""
from playwright.sync_api import sync_playwright

origin = 'https://app.climatecareafrica.org'
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (1440,390):
        page = browser.new_page(viewport=dict(width=width,height=900))
        errors = []
        page.on('pageerror',lambda error: errors.append('JavaScript'))
        page.on('console',lambda msg: errors.append('Google Maps') if 'Google Maps JavaScript API error' in msg.text else None)
        assert page.goto(origin+'/',wait_until='domcontentloaded').status==200
        assert page.get_by_text('Explore Map',exact=True).is_visible()
        page.get_by_text('Restoration map',exact=True).click()
        page.wait_for_url(origin+'/restoration/')
        page.wait_for_function("Array.from(document.querySelectorAll('.gm-style img')).filter(i=>i.naturalWidth>=256).length>=4")
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        assert 'Sample planting partner' not in page.locator('main').inner_text()
        assert 'Nairobi · GIS demonstration' not in page.locator('main').inner_text()
        assert page.request.get(origin+'/restoration/?manage=1').status==403
        assert page.request.get(origin+'/restoration/partners/sample-partner/').status==404
        report=page.request.get(origin+'/restoration/?download=geojson')
        assert report.status==200 and report.json()['features']==[]
        assert not errors,errors
        print(width,'GIS map loaded, private workspace protected, empty GeoJSON verified',flush=True)
        page.close()
    browser.close()

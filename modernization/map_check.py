"""Exercise the public demo through the private staging tunnel."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright

host = 'http://127.0.0.1:8081'
def read(path):
    with urlopen(host + path, timeout=30) as r:
        return r.read()

assert b'Explore Map' in read('/')
assert len(json.loads(read('/demo/species/'))) > 1000
for site in (1,2):
    for suffix in ('/', '/popup', '/detail'):
        assert read(f'/demo/features/{site}{suffix}')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    grids, failures, provider_errors = [], [], []
    def console(message):
        if 'Google Maps JavaScript API error' in message.text:
            provider_errors.append(message.text.split('?')[0].splitlines()[0][:100])
    page.on('console', console)
    page.on('pageerror', lambda error: failures.append(str(error)[:120]))
    def record(r):
        if r.url.startswith(host):
            if r.status >= 400:
                failures.append((r.status,r.url.split('?')[0][:120]))
            if '.grid.json?' in r.url:
                grids.append(r)
    page.on('response',record)
    page.goto(host+'/demo/map/', wait_until='domcontentloaded')
    page.wait_for_timeout(10000)
    assert page.locator('.leaflet-tile-loaded').count(), failures[:3]
    assert '1 empty planting site' in page.locator('body').inner_text()
    assert not failures,failures[:4]
    grid_tiles = {g.url.split('?')[0][len(host):]:g.json() for g in grids}
    ids=set()
    for path,grid in grid_tiles.items():
        assert len(grid['grid']) == 64 and all(len(row)==64 for row in grid['grid'])
        ids.update(rec['id'] for rec in grid['data'].values())
    print('Visible features:',sorted(ids),'in',len(grid_tiles),'grid tiles')
    assert ids
    for path,grid in grid_tiles.items():
        if not grid['data']:
            continue
        params = {'instance_id':1, 'restrict':'["Plot"]'}
        missing = read(path+'?'+urlencode(dict(params,q='{"species.id":-1}')))
        assert not json.loads(missing)['data']
        for record in grid['data'].values():
            key=record['id']
            match=read(path+'?'+urlencode(dict(params,q=json.dumps({'plot.id':key}))))
            assert {r['id'] for r in json.loads(match)['data'].values()}=={key}
        try:
            read(path+'?instance_id=99999999')
        except HTTPError as e:
            assert e.code==404
        else:
            raise AssertionError('Unknown map accessible')
    print('Inventory, feature detail, grid and search selection passed')
    assert not provider_errors, provider_errors
    assert page.locator('.gm-style').count(), 'Google basemap absent'
    print('Google basemap container present without API errors')
    browser.close()

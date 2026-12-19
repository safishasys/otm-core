"""Read-only acceptance on the private staging demonstration."""
from pathlib import Path
from playwright.sync_api import sync_playwright

base='http://127.0.0.1:8081/restoration/'
out=Path('output/gis-review')
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for width in [1440,390]:
        p=b.new_page(viewport=dict(width=width,height=980))
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)[:80]))
        def open_map(url,codes):
            p.goto(base+url,wait_until='domcontentloaded')
            p.wait_for_selector('.gm-style')
            p.wait_for_function("Array.from(document.querySelectorAll('.gm-style img')).filter(i=>i.naturalWidth>=256).length>=4")
            p.wait_for_timeout(3000)
            actual=p.locator('svg.canopy path[data-code]').evaluate_all('a=>a.map(i=>i.dataset.code).sort()')
            print(width,url,actual,errors,flush=True)
            assert actual==codes and not errors
            assert p.evaluate('document.body.scrollWidth<=innerWidth')
        open_map('',['CCA-000001','CCA-000004'])
        m=p.locator('#map')
        m.screenshot(path=out/f'canopy-{width}.png')
        if width==1440:
            p.screenshot(path=out/'canopy-dashboard.png',full_page=True)
        p.select_option('#status','Adopted')
        assert p.locator('svg.canopy path[data-code]:visible').count()==0
        p.select_option('#status','Planted')
        assert p.locator('svg.canopy path[data-code]:visible').count()==1
        p.select_option('#status','')
        box=p.locator('svg.canopy [data-code="CCA-000004"]').bounding_box()
        p.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
        p.wait_for_selector('.gm-style-iw')
        assert 'CCA-000004' in p.locator('.gm-style-iw').inner_text()
        open_map('partners/sample-partner/',['CCA-000001'])
        open_map('clusters/1/',['CCA-000001'])
        m.screenshot(path=out/f'canopy-detail-{width}.png')
        if width==1440:
            box=m.bounding_box()
            x,y=box['x']+220,box['y']+250
            p.mouse.move(x,y)
            p.mouse.down()
            p.mouse.move(x+42,y+35,steps=10)
            p.mouse.up()
            p.wait_for_timeout(900)
            p.mouse.wheel(0,1500)
            p.wait_for_timeout(1800)
            assert not errors
            open_map('clusters/2/',[])
            open_map('clusters/5/',[])
        p.close()
    b.close()

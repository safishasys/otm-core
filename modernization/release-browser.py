import sys
from playwright.sync_api import sync_playwright

origin = "https://app.climatecareafrica.org"
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in [1440,390]:
        page = browser.new_page(viewport={"width":width,"height":850})
        if "--private" in sys.argv:
            def forward(route):
                request=route.request
                assert request.method == "GET"
                response=page.request.get(request.url.replace(origin,"http://127.0.0.1:8082",1),
                                          headers={"Host":"app.climatecareafrica.org"},timeout=45000)
                route.fulfill(response=response)
            page.route(origin+"/**",forward)
        errors=[]
        grids=[]
        def record(r):
            if r.url.startswith(origin):
                if r.status>=400:
                    errors.append(r.status)
                if ".grid.json" in r.url:
                    grids.append(r)
        page.on("response",record)
        page.on("console",lambda m: errors.append("Maps error") if "Google Maps JavaScript API error" in m.text else None)
        page.on("pageerror",lambda m: errors.append("JS error"))
        assert page.goto(origin+"/",wait_until="domcontentloaded").status==200
        assert page.get_by_text("Explore Map").first.is_visible()
        assert page.evaluate("document.body.scrollWidth") <= width
        assert page.goto(origin+"/demo/map/",wait_until="domcontentloaded").status==200
        page.wait_for_timeout(13000)
        tiles=page.locator(".gm-style img").evaluate_all("a=>a.filter(i=>i.naturalWidth>=256).length")
        ids={item["id"] for r in grids for item in r.json()["data"].values()}
        print(width,"Google images",tiles,"grids",len(grids),"features",len(ids),"errors",errors,flush=True)
        assert tiles and ids and not errors
        page.close()
    browser.close()

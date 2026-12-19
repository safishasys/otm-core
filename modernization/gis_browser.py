"""Private VPS staging only. Creates labeled sample data for the review."""
import json, os, secrets, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

base='http://127.0.0.1:8081'
root=base+'/restoration/'
out=Path('output/gis-review')
out.mkdir(parents=True,exist_ok=True)
pic=Path('modernization/overlay/opentreemap/treemap/static/climatecare/cc.png')
credentials=[secrets.token_urlsafe(28) for _ in range(2)]
setup="""
import django, os, sys
os.environ['DJANGO_SETTINGS_MODULE']='opentreemap.settings'
django.setup()
from django.conf import settings
assert 'locmem' in settings.EMAIL_BACKEND
from treemap.models import User
from restoration.models import Owner, Project
from django.db import transaction
with transaction.atomic():
    for i,username in enumerate(['gisreviewowner','gisreviewfield']):
        email=username+'@example.invalid'
        u=User.objects.filter(username=username).first()
        if u is None:
            u=User(username=username,email=email)
        assert u.email==email and not u.is_staff and not u.is_superuser
        u.set_password(sys.stdin.readline().strip())
        if not u.pk:
            u.save()
        else:
            User.objects.filter(pk=u.pk).update(password=u.password,is_active=True)
        if not i:
            Owner.objects.get_or_create(user=u)
"""
import shlex
def fixture(enable):
    code=setup if enable else setup.split('with transaction.atomic():')[0]+"""
with transaction.atomic():
    for username in ('gisreviewowner','gisreviewfield'):
        u=User.objects.get(username=username,email=username+'@example.invalid',is_staff=False,is_superuser=False)
        Owner.objects.filter(user=u).delete()
        for project in Project.objects.filter(managers=u):
            project.managers.remove(u)
        User.objects.filter(pk=u.pk).update(is_active=False)
"""
    remote="cd /opt/mapmytree/modern && docker exec -i mapmytree-modern-web-1 python -c "+shlex.quote(code)
    subprocess.run(['ssh','-o','BatchMode=yes',os.environ['MAPMYTREE_SSH_TARGET'],remote],
                   input='\n'.join(credentials)+'\n' if enable else '',text=True,check=True)
errors=[]
def page(width):
    p=b.new_page(viewport=dict(width=width,height=960),permissions=['geolocation'],geolocation=dict(latitude=-1.238,longitude=36.833))
    p.set_default_timeout(15000)
    p.on('pageerror',lambda e:errors.append(str(e).split('?')[0][:100]))
    p.on('console',lambda m:errors.append('Maps API') if 'Google Maps JavaScript API error' in m.text else None)
    return p
def go(p,url='',status=200):
    r=p.goto(url if url.startswith('http') else root+url,wait_until='domcontentloaded')
    assert r.status==status,(r.status,p.url)
def shot(p,name):
    p.wait_for_timeout(2400)
    assert p.evaluate('document.body.scrollWidth<=innerWidth'),(name,p.evaluate('document.body.scrollWidth'))
    p.screenshot(path=out/(name+'.png'),full_page=True)
    print(name,flush=True)
def submit(p,button='form button',invalid=False):
    with p.expect_navigation(wait_until='domcontentloaded'):
        p.locator(button).first.click()
    msg=p.locator('.errorlist').all_text_contents()
    assert bool(msg)==invalid,(p.url,msg)
def login(p,i):
    go(p,base+'/accounts/login/?next=/restoration/')
    p.fill('[name=username]',['gisreviewowner','gisreviewfield'][i])
    p.fill('[name=password]',credentials[i])
    with p.expect_navigation(wait_until='domcontentloaded'):
        p.press('[name=password]','Enter')
    assert 'login' not in p.url,p.url
def put(p,**fields):
    for key,val in fields.items():
        p.fill('#id_'+key,val)
def loadsite(p):
    shape=dict(type='Polygon',coordinates=[[[36.833,-1.238],[36.835,-1.238],[36.835,-1.237],[36.834,-1.2374],[36.833,-1.237],[36.833,-1.238]]])
    p.set_input_files('#file',dict(name='site.geojson',mimeType='application/json',buffer=json.dumps(shape).encode()))
    p.wait_for_function("document.querySelector('output').textContent.includes('3 full')")
def run():
    a=page(1440)
    login(a,0)
    go(a,'?manage=1')
    exists=a.locator('aside article').count()
    go(a,'edit/site/')
    a.wait_for_selector('.gm-style')
    await_map(a)
    a.click('#gps')
    a.wait_for_timeout(1100)
    for x,y in [(120,180),(300,160),(320,320),(120,360)]:
        a.locator('#map').click(position=dict(x=x,y=y))
        a.wait_for_timeout(440)
    a.wait_for_timeout(500)
    print('draw',a.locator('output').inner_text(),errors,flush=True)
    assert float(a.locator('output').inner_text().split()[1])>0,a.input_value('#id_geometry')[:180]
    a.click('#undo')
    a.click('#clear')
    loadsite(a)
    put(a,name='Nairobi · GIS demonstration')
    await_map(a)
    shot(a,'01-boundary')
    if exists:
        put(a,name='Overlap test')
    submit(a,invalid=bool(exists))
    if exists:
        assert 'overlap' in a.locator('.errorlist').first.inner_text()
    go(a,'?manage=1')
    assert a.locator('aside article').filter(has_text='Nairobi · GIS demonstration').count()==3
    sponsored=2 if a.locator('aside article').filter(has_text='Canopy preview').count() else 1
    if not a.locator('a[href*="/edit/partner/"]').filter(has_text='Edit').count():
        go(a,'edit/partner/')
        put(a,name='Sample planting partner',slug='sample-partner',description='Demonstration only. These figures are synthetic.')
        a.check('#id_approved')
        a.set_input_files('#id_picture',pic)
        submit(a)
    go(a,'?manage=1')
    team=a.locator('.columns article').filter(has_text='Nairobi · GIS demonstration').locator('a[href*="/edit/team/"]').get_attribute('href')
    link=a.locator('aside article a').first.get_attribute('href')
    detail=base+link
    go(a,base+team)
    put(a,email='gisreviewfield@example.invalid')
    submit(a)
    assert 'gisreviewfield' in a.locator('main').inner_text()
    go(a,detail)
    if a.locator('a[href*="/edit/adopt/"]').count():
        a.click('a[href*="/edit/adopt/"]')
        a.select_option('#id_partner',index=1)
        put(a,reference='Private sample reference',start='2026-01-01')
        a.set_input_files('#id_proof',pic)
        submit(a)
    go(a,detail)
    a.click('a[href*="/edit/shape/"]')
    await_map(a)
    shot(a,'02-edit')
    other=json.loads(a.locator('#others').text_content())[0]
    original=a.input_value('#id_geometry')
    a.set_input_files('#file',dict(name='occupied.geojson',mimeType='application/json',buffer=json.dumps(other).encode()))
    a.wait_for_function("g=>document.querySelector('#id_geometry').value!==g",arg=original)
    submit(a,invalid=True)
    assert 'overlap' in a.locator('.errorlist').first.inner_text(),a.locator('.errorlist').all_text_contents()
    go(a,detail)
    a.click('a[href*="/edit/shape/"]')
    await_map(a)
    submit(a)
    go(a,'?manage=1')
    if a.locator('form[action*="publish/project"] button[value=yes]').count():
        submit(a,'form[action*="publish/project"] button')
    f=page(390)
    login(f,1)
    go(f,'edit/site/',403)
    go(f,detail)
    assert 'Private sample reference' not in f.locator('main').inner_text()
    count=f.locator('section').last.locator('article').count()
    if count:
        f.click('a[href*="/edit/visit/"]')
        f.select_option('#id_kind','inspect')
        put(f,alive='101',date='2026-10-25')
        submit(f,invalid=True)
        assert 'Maximum original trees' in f.locator('.errorlist').first.inner_text()
        go(f,detail)
    for i,(kind,fields) in enumerate([('plant',dict(species='African olive, 60\nCroton, 40')),('inspect',dict(alive='82')),('replace',dict(species='Croton, 12')),('maintain',dict(notes='Sample record · mulching and watering'))]):
        if count>i:continue
        f.click('a[href*="/edit/visit/"]')
        f.select_option('#id_kind',kind)
        put(f,date=f'2026-0{i+2}-10',**fields)
        if not i:
            f.set_input_files('#id_photo',pic)
            shot(f,'03-mobile-field')
        submit(f)
    go(a,detail)
    assert a.locator('a[href*="/images/proof/"]').count()==1
    proof=base+a.locator('a[href*="/images/proof/"]').get_attribute('href')
    assert f.request.get(proof).status==403
    if a.locator('form[action*="publish/visit"] button[value=yes]').count():
        submit(a,'form[action*="publish/visit"] button[value=yes]')
    go(a,base+team)
    put(a,email='gisreviewfield@example.invalid')
    a.select_option('#id_action','remove')
    submit(a)
    go(f,detail,403)
    go(a,'?manage=1')
    await_map(a)
    shot(a,'04-workspace')
    for width in (1440,390):
        p=page(width)
        go(p,'?manage=1',403)
        assert p.request.get(proof).status==403
        go(p)
        await_map(p)
        assert '82.0%' in p.locator('.metrics').inner_text()
        shot(p,'05-public-'+str(width))
        p.fill('#search','Sample planting')
        assert p.locator('aside article:visible').count()==sponsored
        p.select_option('#status','Available')
        assert p.locator('#none').is_visible()
        p.select_option('#status','Monitored')
        p.click('button.locate:visible')
        p.wait_for_selector('.gm-style-iw')
        p.click('.gm-style-iw a[href*="partners"]')
        await_map(p)
        shot(p,'06-partner-'+str(width))
        assert p.locator('aside article').count()==sponsored
        for fmt in ('csv','geojson','pdf'):
            with p.expect_download() as d:
                p.click('a[download][href*="'+fmt+'"]')
            data=d.value.path().read_bytes()
            assert b'Private sample' not in data
            assert {'pdf':b'%PDF','csv':b'CCA-','geojson':b'FeatureCollection'}[fmt] in data
            if fmt=='geojson':
                assert len(json.loads(data)['features'])==sponsored
            if width==1440:
                (out/('sample-partner.'+fmt)).write_bytes(data)
        p.click('aside article a')
        await_map(p)
        assert 'Private sample' not in p.locator('main').inner_text()
        assert p.locator('.photo').evaluate('i=>i.naturalWidth')>0
        shot(p,'07-journal-'+str(width))
    assert not errors,errors
    print('GIS browser checks passed')
def await_map(p):
    p.wait_for_selector('.gm-style')
    p.wait_for_function("Array.from(document.querySelectorAll('.gm-style img')).filter(i=>i.naturalWidth>=256).length>=4",timeout=30000)
with sync_playwright() as pw:
    b=pw.chromium.launch()
    fixture(True)
    try:
        run()
    finally:
        print('Browser errors',errors[:4])
        b.close()
        fixture(False)

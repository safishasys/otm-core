import json
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.gis.geos import Polygon, MultiPolygon
from treemap.tests import make_user
from . import gis
from .models import Owner, Project, Partner, Cluster, Adoption, Visit
from .reports import inventory, totals
from .forms import today, VisitForm

ROOT='/restoration/'


def shape():
    return gis.parse('{"type":"Polygon","coordinates":[[[36,-1],[36.002,-1],[36.002,-0.999],[36.001,-0.9994],[36,-0.999],[36,-1]]]}')


class RestorationTest(TestCase):
    def setUp(self):
        self.user=make_user(username='siteowner')
        Owner.objects.create(user=self.user)
        self.client.force_login(self.user)
        self.p=gis.create_site('Forest',shape())
        self.c=self.p.clusters.first()
        self.url=ROOT+'clusters/%s/'%self.c.pk

    def test_splits(self):
        cs=list(self.p.clusters.all())
        self.assertEqual(len(cs),3)
        for i,c in enumerate(cs):
            self.assertLess(abs(gis.area(c.shape)-5000),.1)
            self.assertTrue(self.p.boundary.buffer(1e-10).covers(c.shape))
            for other in cs[:i]:
                self.assertLess(c.shape.intersection(other.shape).area,1e-16)
        self.assertGreater(self.p.sqm-len(cs)*5000,0)
        with self.assertRaises(ValidationError):
            gis.create_site('Conflict',shape())
        with self.assertRaises(ValidationError):
            gis.reshape(cs[0],cs[1].shape)

    def test_invalid(self):
        for raw in ('{}','not-json','{"type":"Point","coordinates":[1,2]}'):
            with self.assertRaises(ValidationError):
                gis.parse(raw)

    def test_canopy_visibility(self):
        self.p.published=True
        self.p.save()
        self.c.published=True
        self.c.save()
        def state(query=''):
            return self.client.get(self.url+query).context['rows'][0]['properties']['status']
        self.assertEqual(state(),'Available')
        partner=Partner.objects.create(name='Example',slug='example',approved=True)
        Adoption.objects.create(cluster=self.c,partner=partner,start=today(),author=self.user)
        self.assertEqual(state(),'Adopted')
        v=Visit.objects.create(cluster=self.c,kind='plant',date=today(),author=self.user,species={'Olive':50})
        self.assertEqual(state(),'Adopted')
        self.assertEqual(state('?manage=1'),'Planted')
        v.published=True
        v.save()
        self.assertEqual(state(),'Planted')
        Visit.objects.create(cluster=self.c,kind='inspect',date=today(),author=self.user,alive=40,published=True)
        self.assertEqual(state(),'Monitored')

    def test_drafts(self):
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertContains(self.client.get(ROOT+'?manage=1'),'Forest')
        self.client.post(ROOT+f'publish/project/{self.p.pk}/',dict(publish='yes'))
        self.client.logout()
        self.assertContains(self.client.get(self.url),self.c.code)
        self.assertEqual(self.client.get(ROOT+'?manage=1').status_code,403)
        self.assertEqual(self.client.post(ROOT+'edit/site/',{}).status_code,403)

    def test_adoption(self):
        sponsor=Partner.objects.create(name='Corporate',slug='corporate')
        path=ROOT+f'edit/adopt/{self.c.pk}/'
        data=dict(start=today(),partner=sponsor.pk)
        self.assertEqual(self.client.post(path,data).status_code,302)
        self.assertEqual(self.client.post(path,data).status_code,200)
        self.assertEqual(Adoption.objects.count(),1)
        self.assertEqual(self.client.get(ROOT+'partners/corporate/').status_code,404)
        sponsor.approved=True
        sponsor.save()
        self.client.post(ROOT+f'publish/project/{self.p.pk}/',dict(publish='yes'))
        self.assertContains(self.client.get(ROOT+'partners/corporate/'),self.c.code)
        self.assertEqual(totals(inventory(Project.objects.all()))['adopted'],.5)
        self.client.post(ROOT+f'edit/end/{self.c.pk}/',dict(end=today()))
        self.assertEqual(totals(inventory(Project.objects.all()))['adopted'],0)

    def test_field(self):
        member=make_user(username='field')
        self.client.force_login(member)
        path=ROOT+f'edit/visit/{self.c.pk}/'
        self.assertEqual(self.client.get(path).status_code,403)
        self.p.managers.add(member)
        for kind,extra in [('plant',dict(species='Olive, 60\nCedar,40')),('inspect',dict(alive=75)),('replace',dict(species='Cedar, 10'))]:
            self.assertEqual(self.client.post(path,dict(kind=kind,date=today(),**extra)).status_code,302)
        s=totals(inventory(Project.objects.all(),True))
        self.assertEqual((s['planted'],s['survival'],s['replacements']),(100,75,10))
        self.assertEqual(self.client.post(path,dict(kind='inspect',date=today(),alive=110)).status_code,200)
        self.assertEqual(Visit.objects.count(),3)
        self.assertEqual(self.client.post(ROOT+f'publish/project/{self.p.pk}/',dict(publish='yes')).status_code,403)
        self.p.managers.remove(member)
        self.assertEqual(self.client.get(path).status_code,403)

    def test_exports(self):
        for kind,marker in [('csv',b'CCA-'),('geojson',b'FeatureCollection'),('pdf',b'%PDF')]:
            response=self.client.get(ROOT+'?manage=1&download='+kind)
            self.assertIn(marker,response.content)
            self.assertNotIn(b'CCA-',self.client.get(ROOT+'?download='+kind).content)

    def test_forms(self):
        for route in ('site/','partner/',f'team/{self.p.pk}/',f'shape/{self.c.pk}/',f'visit/{self.c.pk}/'):
            response=self.client.get(ROOT+'edit/'+route)
            self.assertEqual(response.status_code,200)
            self.assertNotContains(response,'This field is required.')
        self.assertFalse(VisitForm(dict(kind='plant',date=today(),species='Olive,-2')).is_valid())

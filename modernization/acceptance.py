# Run after the isolated database guard in smoke.py.
from treemap.tests import make_commander_user, make_simple_boundary
from treemap.ecobenefits import TreeBenefitsCalculator
import requests
t = Tree.objects.first()
instance = t.instance
assert TreeBenefitsCalculator().benefits_for_object(instance,t.plot)[2] == "MISSING_REGION"
print("Nairobi correctly reports unsupported region")
c = Client(HTTP_HOST="localhost",HTTP_USER_AGENT="Release")
b = make_simple_boundary("Release")
instance.boundaries.add(b)
r = c.get(f"/demo/boundaries/{b.pk}/geojson/")
assert r.status_code == 200 and b"coordinates" in r.content
print("boundary GeoJSON passed")
user = make_commander_user(instance,"releasecheck")
c.force_login(user)
plot = Plot.objects.exclude(pk__in=Tree.objects.values_list("plot_id",flat=True)).first()
new = Tree(instance=instance,plot=plot,diameter=10)
new.save_with_user(user)
r = c.delete(f"/demo/features/{plot.pk}/trees/{new.pk}/",content_type="application/json",data="{}")
print("delete",r.status_code)
assert r.status_code == 200 and not Tree.objects.filter(pk=new.pk).exists()
print("tree deletion passed")
r = requests.get(settings.ECO_SERVICE_URL+"/eco.json",params=dict(otmcode="CEAT",diameter=1630,region="NoEastXXX",instanceid=instance.pk,speciesid=t.species_id),timeout=15)
print("eco",r.status_code,r.text[:150])
r.raise_for_status()
assert r.json()["Benefits"]["co2_storage"] > 0
print("live eco passed")

import django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','opentreemap.settings')
django.setup()
from django.db import transaction
from django.test import Client
from treemap.tests import make_instance
from treemap.models import Instance

with transaction.atomic():
    client = Client(HTTP_HOST='localhost')
    Instance.objects.update(is_public=False)
    def home(path='/'):
        r = client.get(path)
        assert r.status_code == 200
        return r.content.decode('utf8')
    assert 'Explore Map' not in home()
    assert '/demo/map/' not in home('/?maps=1')
    make_instance('Pine',True,'pine')
    assert '/pine/map/' in home()
    make_instance('Oak',True,'oak')
    assert '?maps=1' in home()
    selection = home('/?maps=1')
    assert '/oak/map/' in selection and '/pine/map/' in selection
    assert '/demo/map/' not in selection
    assert client.get('/demo/map/').status_code == 302
    transaction.set_rollback(True)
print('Zero, one and multiple public maps and private access passed')

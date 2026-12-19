import os, django, tempfile
from io import BytesIO
from PIL import Image
os.environ['DJANGO_SETTINGS_MODULE'] = 'opentreemap.settings'
from django.conf import settings
name = os.environ['TEST_DB']
assert name.startswith('smoke_')
settings.DATABASES['default']['NAME'] = name
settings.MEDIA_ROOT = tempfile.mkdtemp()
settings.CELERY_BROKER_URL = settings.BROKER_URL = 'redis://redis:6379/13'
settings.CELERY_RESULT_BACKEND = 'redis://redis:6379/14'
settings.CELERY_TASK_DEFAULT_QUEUE = name
settings.CELERY_TASK_DEFAULT_ROUTING_KEY = name
django.setup()
from django.test import Client
from django.db import connection
from treemap.models import User, Plot, Tree, TreePhoto
from exporter.models import ExportJob
from exporter.tasks import async_csv_export
from importer.tasks import TreeImportEvent, run_import_event_validation
cur = connection.cursor()
cur.execute('select current_database()')
assert cur.fetchone()[0] == name
user = User.objects.filter(is_active=True).first()
pw = os.urandom(24).encode('hex')
user.set_password(pw)
User.objects.filter(pk=user.pk).update(password=user.password)
client = Client(HTTP_HOST='localhost')
assert client.login(username=user.username, password=pw)
assert client.get('/demo/map/').status_code == 200
print('login and map passed')
plot = Plot.objects.exclude(pk__in=Tree.objects.values_list('plot_id',flat=True)).first()
tree = Tree(instance=plot.instance,plot=plot,diameter=10)
tree.save_with_user(user)
tree.diameter = 12
tree.save_with_user(user)
assert Tree.objects.get(pk=tree.pk).diameter == 12
print('add and edit passed')
photo = TreePhoto(tree=tree, map_feature=plot, instance=plot.instance)
data = BytesIO()
Image.new('RGB',(300,300)).save(data,'JPEG')
photo.set_image(data)
photo.save_with_user(user)
assert photo.image.size and photo.thumbnail.size
print('photo and thumbnail passed')
job = ExportJob.objects.create(user=user,instance=plot.instance)
from opentreemap.celery import app
app.set_current()
app.set_default()
import celery.contrib.testing.tasks
from celery.contrib.testing.worker import start_worker
import time
assert app.conf.broker_url.endswith('/13') and app.conf.task_default_queue == name
with start_worker(app, perform_ping_check=False, pool='solo', concurrency=1):
    async_csv_export.delay(job.pk,'species','','').get(timeout=45)
    job.refresh_from_db()
    assert job.status == job.COMPLETE and job.outfile.size
    print('queued species export passed')
    ev = TreeImportEvent.objects.create(owner=user,instance=plot.instance,file_name='demo.csv')
    run_import_event_validation.delay('tree', ev.pk, BytesIO('point x,point y\n36.82,-1.28\n')).get(timeout=45)
    for _ in range(45):
        ev.refresh_from_db()
        if ev.status == ev.FINISHED_VERIFICATION:
            break
        time.sleep(1)
    print('queued import validation',ev.status,ev.errors)
    assert ev.row_count == 1 and ev.status == ev.FINISHED_VERIFICATION

import os, django, tempfile
from io import BytesIO
from PIL import Image
os.environ['DJANGO_SETTINGS_MODULE'] = 'opentreemap.settings'
from django.conf import settings
name = os.environ['TEST_DB']
assert name.startswith('smoke_')
settings.DATABASES['default']['NAME'] = name
settings.MEDIA_ROOT = '/tmp/recovery-media' if os.getenv('DRILL') else tempfile.mkdtemp()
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
if os.getenv('DRILL') == 'verify':
    photo = TreePhoto.objects.order_by('-pk').first()
    assert photo.tree.diameter == 12
    for field in (photo.image, photo.thumbnail):
        with field.open('rb') as f:
            Image.open(f).verify()
    assert ExportJob.objects.order_by('-pk').first().outfile.size > 0
    assert TreeImportEvent.objects.order_by('-pk').first().status == TreeImportEvent.FINISHED_CREATING
    print('Restored tree, original photo, thumbnail, import and export verified')
    raise SystemExit(0)
user = User.objects.filter(is_active=True).first()
pw = os.urandom(24).hex()
user.set_password(pw)
User.objects.filter(pk=user.pk).update(password=user.password)
client = Client(HTTP_HOST='localhost',HTTP_USER_AGENT='Mozilla')
assert client.login(username=user.username, password=pw)
assert client.get('/demo/map/').status_code == 200
print('login and map passed')
assert client.get('/admin/').status_code == 302
assert not user.is_staff
User.objects.filter(pk=user.pk).update(is_staff=True, is_superuser=True)
try:
    assert client.get('/admin/').status_code == 200
finally:
    User.objects.filter(pk=user.pk).update(is_staff=False, is_superuser=False)
print('admin authorization passed on disposable account')
form = Client(enforce_csrf_checks=True, HTTP_HOST='localhost', HTTP_USER_AGENT='Mozilla')
credentials = dict(username=user.username, password=pw)
assert form.post('/accounts/login/', credentials, secure=True).status_code == 403
assert form.get('/accounts/login/', secure=True).status_code == 200
token = form.cookies[settings.CSRF_COOKIE_NAME]
assert token['secure']
response = form.post('/accounts/login/', dict(credentials, csrfmiddlewaretoken=token.value),
                     secure=True, HTTP_REFERER='https://localhost/accounts/login/')
assert response.status_code == 302 and form.session.get('_auth_user_id') == str(user.pk)
assert form.cookies[settings.SESSION_COOKIE_NAME]['secure']
print('CSRF and secure session cookie checks passed')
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
    run_import_event_validation.delay('tree', ev.pk, 'point x,point y\n36.82,-1.28\n').get(timeout=45)
    for _ in range(45):
        ev.refresh_from_db()
        if ev.status == ev.FINISHED_VERIFICATION:
            break
        time.sleep(1)
    print('queued import validation',ev.status,ev.errors)
    assert ev.row_count == 1 and ev.status == ev.FINISHED_VERIFICATION
    from importer.models.base import GenericImportRow
    from importer.tasks import commit_import_event
    from exporter.tasks import simple_async_csv, custom_async_csv
    before = Plot.objects.count()
    ev.status = ev.CREATING
    ev.update_progress_timestamp_and_save()
    ev.rows().update(status=GenericImportRow.WAITING)
    commit_import_event.delay('tree', ev.pk).get(timeout=45)
    for _ in range(45):
        ev.refresh_from_db()
        if ev.status == ev.FINISHED_CREATING:
            break
        time.sleep(1)
    row = ev.rows().get()
    assert ev.status == ev.FINISHED_CREATING and row.status == row.SUCCESS, (ev.status, row.status, row.errors)
    assert Plot.objects.count() == before + 1
    print('queued import commit passed')
    for task, args in [(simple_async_csv, ('importer.views.export_all_species', '')),
                       (custom_async_csv, ('rows.csv', ['name']))]:
        job = ExportJob.objects.create(user=user, instance=plot.instance)
        prefix = ([{'name': 'Café'}],) if task == custom_async_csv else ()
        task.delay(*prefix, job.pk, *args).get(timeout=45)
        job.refresh_from_db()
        assert job.status == job.COMPLETE and job.outfile.size
        if prefix:
            assert 'Café' in job.outfile.read().decode()
        print(task.name, 'passed')

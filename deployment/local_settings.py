import os
DEBUG = False
ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'app.climatefrontiers.net']
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECRET_KEY = os.environ['DJANGO_SECRET']
ROOT_URLCONF = 'staging_urls'
STATIC_ROOT = '/srv/static'
MEDIA_ROOT = '/srv/media'
DATABASES = {'default': dict(ENGINE='django.contrib.gis.db.backends.postgis',
                             NAME='ci', HOST='db', USER='otm',
                             PASSWORD=os.environ['OTM_DB_PASSWORD'])}
BROKER_URL = CELERY_BROKER_URL = 'redis://redis:6379/0'
CELERY_RESULT_BACKEND = 'redis://redis:6379/1'
ECO_SERVICE_URL = 'http://eco:13000'
WEBPACK_DEV_SERVER = None
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
from provider import GOOGLE_MAPS_API_KEY

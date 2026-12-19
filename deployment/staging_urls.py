from django.conf.urls import url
from django.contrib import admin
from opentreemap.urls import urlpatterns as original
urlpatterns = [url(r'^admin/', admin.site.urls)] + original

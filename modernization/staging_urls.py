from django.urls import path
from django.contrib import admin
from opentreemap.urls import urlpatterns as original

urlpatterns = [path("admin/", admin.site.urls)] + original

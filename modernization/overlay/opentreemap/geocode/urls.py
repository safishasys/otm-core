from django.urls import path
from django.http import HttpResponseNotFound
from .views import geocode_view, suggest_view

urlpatterns = [
    path('get-geocode-token', lambda request: HttpResponseNotFound()),
    path('geocode', geocode_view, name='geocode'),
    path('geocode-suggest', suggest_view, name='geocode_suggest'),
]

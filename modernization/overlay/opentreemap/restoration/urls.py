from django.urls import path
from django.views.decorators.cache import never_cache
from . import views

urlpatterns = [path(route,never_cache(view)) for route,view in [
    ('',views.dashboard),
    ('partners/<slug:slug>/',views.dashboard),
    ('clusters/<int:pk>/',views.detail),
    ('images/<str:kind>/<int:pk>/',views.image),
    ('edit/<str:action>/',views.edit),
    ('edit/<str:action>/<int:pk>/',views.edit),
    ('publish/<str:kind>/<int:pk>/',views.publish),
]]

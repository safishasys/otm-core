"""Authenticated GeoDjango tile endpoint. Served by an independent Gunicorn pool."""
from io import BytesIO
import json
import math
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "opentreemap.settings")
from django.conf import settings
settings.ROOT_URLCONF = __name__
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()

from django.contrib.gis.geos import Polygon
from django.db.models import Q, Exists, OuterRef
from django.http import HttpResponse, JsonResponse, Http404
from django.urls import re_path
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from PIL import Image, ImageDraw
from treemap.models import Instance, Plot, Tree
from treemap.search import Filter, ParseException
from stormwater.models import PolygonalMapFeature

HALF_WORLD = 20037508.342789244
COLORS = ['#ffffff','#F6F9F4','#D7EBC7','#B8DD9B','#99CF6F','#7AC143','#5BA63B','#3D8C33','#1E722B','#005824']


def grid_code(index):
    code = index + 32
    if code >= 34:
        code += 1
    if code >= 92:
        code += 1
    return chr(code)


class Tile:
    def __init__(self, zoom, x, y, grid):
        self.zoom = zoom
        self.grid = grid
        width = 2 * HALF_WORLD / (1 << zoom)
        self.left = x * width - HALF_WORLD
        self.top = HALF_WORLD - y * width
        self.scale = 256 / width
        margin = 12 / self.scale
        self.box = Polygon.from_bbox((self.left-margin, self.top-width-margin,
                                      self.left+width+margin, self.top+margin))
        self.box.srid = 3857
        self.image = Image.new('I' if grid else 'RGBA', (512,512))
        self.draw = ImageDraw.Draw(self.image)
        self.keys = ['']
        self.data = {}

    def pixel(self, x, y):
        return ((x-self.left)*self.scale*2, (self.top-y)*self.scale*2)

    def marker(self, pk, geom, kind, tree):
        x,y = self.pixel(geom.x,geom.y)
        r = {15:8,16:12,17:15}.get(self.zoom,20 if self.zoom >= 18 else 5)
        if self.grid:
            key = str(pk)
            if key not in self.data:
                self.keys.append(key)
                self.data[key] = {'id':pk}
            self.draw.ellipse((x-r,y-r,x+r,y+r), fill=len(self.keys)-1)
        else:
            color = ('#8BAA3C' if tree else '#E1C6FF') if kind == 'Plot' else '#388E8E'
            stroke = '#D4B5F9' if not tree and kind == 'Plot' else '#b6ce78'
            self.draw.ellipse((x-r,y-r,x+r,y+r), fill=color,
                              outline=stroke if self.zoom>=15 else None,width=2)

    def polygon(self, geom, fill, line, width):
        clipped = geom.intersection(self.box)
        if clipped.empty:
            return
        polygons = [clipped] if clipped.geom_type=='Polygon' else clipped
        for poly in polygons:
            if getattr(poly,'geom_type','') != 'Polygon':
                continue
            for n, ring in enumerate(poly):
                pts=[self.pixel(*p[:2]) for p in ring.coords]
                if fill:
                    self.draw.polygon(pts,fill=fill if n==0 else (0,0,0,0))
                self.draw.line(pts,fill=line,width=width)

    def response(self):
        if self.grid:
            pixels = self.image.load()
            rows = [''.join(grid_code(pixels[x,y]) for x in range(4,512,8))
                    for y in range(4,512,8)]
            return JsonResponse({'grid':rows,'keys':self.keys,'data':self.data})
        out = BytesIO()
        self.image.resize((256,256),Image.Resampling.LANCZOS).save(out,'PNG')
        return HttpResponse(out.getvalue(),content_type='image/png')


def features(tile, instance, params, polygons):
    allowed = json.loads(params.get('restrict',json.dumps(instance.map_feature_types)))
    if not isinstance(allowed,list):
        raise ValueError
    search = Filter(params.get('q',''),params.get('show',''),instance)
    for model in instance.map_feature_classes:
        if model.__name__ not in allowed:
            continue
        if polygons and not issubclass(model, PolygonalMapFeature):
            continue
        qs = search.get_objects(model).filter(instance=instance)
        if polygons:
            for shape in qs.filter(polygon__intersects=tile.box).values_list('polygon',flat=True):
                tile.polygon(shape, (112,187,187,102),'#388E8E',6)
            continue
        if not params.get('q') and not params.get('show'):
            qs = qs.filter(Q(hide_at_zoom__isnull=True)|Q(hide_at_zoom__lt=tile.zoom))
        qs = qs.filter(geom__intersects=tile.box).order_by('pk')
        qs = qs.annotate(occupied=Exists(Tree.objects.filter(plot_id=OuterRef('pk'))))
        for row in qs.values_list('pk','geom','feature_type','occupied').distinct().iterator():
            tile.marker(*row)


@never_cache
@require_GET
def serve(request, table, z, x, y, ext):
    try:
        z,x,y = int(z),int(x),int(y)
        if z>23 or max(x,y)>=(1<<z):
            raise Http404
        instance = Instance.objects.get(pk=int(request.GET['instance_id']))
        if not instance.is_accessible_by(request.user):
            raise Http404
        tile = Tile(z,x,y,ext=='grid.json')
        if table in ('treemap_mapfeature','stormwater_polygonalmapfeature'):
            features(tile,instance,request.GET,table.startswith('stormwater'))
        else:
            shapes = instance.boundaries.filter(geom__intersects=tile.box)
            if table=='treemap_boundary':
                if z>=16:
                    for b in shapes.filter(searchable=True):
                        tile.polygon(b.geom,None,'#777777AA',2)
            else:
                low, high = float(request.GET['canopyMin']), float(request.GET['canopyMax'])
                if not (math.isfinite(low) and math.isfinite(high)):
                    raise ValueError
                for b in shapes.filter(category=request.GET['category'],canopy_percent__range=(low,high)):
                    color = COLORS[min(9,max(0,int(b.canopy_percent*10)))]
                    tile.polygon(b.geom,color,'#222222',1)
                    if z>=10:
                        point = b.geom.point_on_surface
                        text = f"{b.name.split(' (')[0]} ({b.canopy_percent*100:.1f}%)"
                        tile.draw.text(tile.pixel(point.x,point.y),text,fill='black',anchor='mm',font_size=24)
        return tile.response()
    except Instance.DoesNotExist:
        raise Http404
    except (ValueError,KeyError,TypeError,ParseException):
        return HttpResponse(status=400)


def handler404(request, exception):
    return HttpResponse(status=404)


urlpatterns = [re_path(
    r'^[^/]+/database/otm/table/(?P<table>treemap_mapfeature|stormwater_polygonalmapfeature|treemap_boundary|treemap_canopy_boundary)/'
    r'(?P<z>\d{1,2})/(?P<x>\d{1,8})/(?P<y>\d{1,8})\.(?P<ext>png|grid\.json)$',serve)]

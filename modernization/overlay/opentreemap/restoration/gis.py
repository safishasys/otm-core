import json
import math
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon, Polygon
from django.core.exceptions import ValidationError
from django.db import connection
from .models import Cluster, Project

UNIT = 5000
EPS = 0.1  # square metres, final geodesic tolerance


def area(g):
    with connection.cursor() as c:
        c.execute("SELECT ST_Area(ST_GeomFromEWKB(%s)::geography)", [bytes(g.ewkb)])
        return c.fetchone()[0]


def multi(g):
    if g.geom_type == 'Polygon':
        return MultiPolygon(g, srid=4326)
    if g.geom_type == 'MultiPolygon':
        return g
    parts = []
    if g.geom_type == 'GeometryCollection':
        for part in g:
            if part.geom_type in ('Polygon', 'MultiPolygon'):
                parts.extend(list(multi(part)))
    return MultiPolygon(*parts, srid=4326)


def parse(raw):
    try:
        obj = json.loads(raw)
        if obj['type'] == 'FeatureCollection':
            obj, = obj['features']
        if obj['type'] == 'Feature':
            obj = obj['geometry']
        if obj['type'] not in ('Polygon','MultiPolygon') or 'crs' in obj:
            raise ValueError
        g = multi(GEOSGeometry(json.dumps(obj,allow_nan=False), srid=4326))
        x,y,X,Y = g.extent
        if (g.empty or not g.valid or g.hasz or g.num_coords > 5000 or
                not (-180 <= x < X <= 180 and -85 <= y < Y <= 85) or max(X-x,Y-y)>2):
            raise ValueError
        return g
    except Exception as e:
        raise ValidationError('Use one valid local WGS84 Polygon or MultiPolygon with at most 5,000 vertices.') from e


def cut(g, target):
    # Bisect along the longer axis. Keep holes and all disconnected pieces.
    x,y,X,Y = g.extent
    vertical = (X-x)*math.cos(math.radians((y+Y)/2)) >= Y-y
    lo,hi = (x,X) if vertical else (y,Y)
    for _ in range(48):
        mid = (lo+hi)/2
        box = Polygon.from_bbox((x-1,y-1,mid if vertical else X+1,Y+1 if vertical else mid))
        box.srid = 4326
        left = multi(g.intersection(box))
        diff = area(left)-target if not left.empty else -target
        if abs(diff)<0.0001:
            return left, multi(g.difference(box))
        if diff < 0:
            lo = mid
        else:
            hi = mid
    raise ValidationError('Cannot subdivide this outline accurately. Split it into smaller sites.')


def divide(g, n):
    if n < 1:
        return
    if n == 1:
        size = area(g)
        if size > UNIT+EPS:
            g,_ = cut(g,UNIT)
        if not g.valid or abs(area(g)-UNIT)>EPS:
            raise ValidationError('Area precision failed. Adjust the boundary or split the site.')
        yield g
        return
    left,right = cut(g,UNIT*(n//2))
    yield from divide(left,n//2)
    yield from divide(right,n-n//2)


def lock_shapes():
    with connection.cursor() as c:
        c.execute('SELECT pg_advisory_xact_lock(50001291)')


def create_site(name, g):
    lock_shapes()
    if Project.objects.filter(boundary__relate=(g,'T********')).exists():
        raise ValidationError('This site overlaps another project.')
    size = area(g)
    n = int((size+0.0001)//UNIT)
    if n > 500:
        raise ValidationError('Please split projects larger than 250 hectares into sites.')
    p = Project.objects.create(name=name,boundary=g,sqm=size)
    Cluster.objects.bulk_create([Cluster(project=p,shape=s) for s in divide(g,n)])
    return p


def reshape(cluster, g):
    lock_shapes()
    if not cluster.project.boundary.buffer(1e-11).covers(g):
        raise ValidationError('Keep the cluster inside its project.')
    if abs(area(g)-UNIT)>EPS:
        raise ValidationError('The cluster must measure 5,000 m². Use Fit half hectare.')
    if Cluster.objects.exclude(pk=cluster.pk).filter(shape__relate=(g,'T********')).exists():
        raise ValidationError('This overlaps another cluster.')
    cluster.shape = g
    cluster.save(update_fields=['shape'])

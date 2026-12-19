from django.conf import settings
from django.contrib.gis.db import models
from django.db.models import Q
from django.utils import timezone


class Owner(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)


class Project(models.Model):
    name = models.CharField(max_length=120, unique=True)
    boundary = models.MultiPolygonField(srid=4326)
    sqm = models.FloatField()
    published = models.BooleanField(default=False)
    managers = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True)

    def __str__(self):
        return self.name


class Partner(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(unique=True, max_length=90)
    description = models.TextField(blank=True, max_length=1500)
    website = models.URLField(blank=True)
    logo = models.BinaryField(null=True)
    approved = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Cluster(models.Model):
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name='clusters')
    shape = models.MultiPolygonField(srid=4326)
    published = models.BooleanField(default=False)

    @property
    def code(self):
        return f'CCA-{self.pk:06d}'

    def __str__(self):
        return self.code


class Adoption(models.Model):
    cluster = models.ForeignKey(Cluster, related_name='adoptions', on_delete=models.PROTECT)
    partner = models.ForeignKey(Partner, on_delete=models.PROTECT)
    start = models.DateField()
    end = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=250, blank=True)
    proof = models.BinaryField(null=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['cluster'], condition=Q(end=None), name='restoration_one_active'),
            models.CheckConstraint(condition=Q(end=None) | Q(end__gte=models.F('start')), name='restoration_period'),
        ]


class Visit(models.Model):
    TYPES = [('plant','Planting'), ('replace','Replacement planting'),
             ('inspect','Survival inspection'), ('maintain','Maintenance')]
    cluster = models.ForeignKey(Cluster, related_name='visits', on_delete=models.PROTECT)
    kind = models.CharField(max_length=10, choices=TYPES)
    date = models.DateField()
    species = models.JSONField(default=dict, blank=True)
    alive = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True, max_length=1500)
    photo = models.BinaryField(null=True)
    published = models.BooleanField(default=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['date','id']

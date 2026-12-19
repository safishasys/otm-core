import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction, IntegrityError
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from . import forms, gis
from .models import Owner, Project, Partner, Cluster, Adoption, Visit
from .reports import inventory, totals, export

ROOT='/restoration/'


def owner(user):
    return user.is_authenticated and user.is_active and (user.is_superuser or Owner.objects.filter(user=user).exists())


def projects(user,managed):
    if not managed:
        return Project.objects.filter(published=True)
    if owner(user):
        return Project.objects.all()
    if user.is_authenticated and user.is_active:
        qs=Project.objects.filter(managers=user)
        if qs.exists():
            return qs
    raise PermissionDenied


def page(request,template,**context):
    return render(request,'restoration/'+template+'.html',dict(
        is_owner=owner(request.user),maps_key=settings.GOOGLE_MAPS_API_KEY,**context))


def dashboard(request,slug=None):
    managed=request.GET.get('manage')=='1' and not slug
    sites=projects(request.user,managed).order_by('name')
    partner=get_object_or_404(Partner,approved=True,slug=slug) if slug else None
    rows=inventory(sites,managed,partner)
    title=partner.name if partner else 'Project workspace' if managed else 'Restoration map'
    fmt=request.GET.get('download')
    if fmt in ('pdf','csv','geojson'):
        return export(fmt,rows,title)
    outlines=[]
    if not partner:
        for p in sites:
            n=sum(r['properties']['project']==p.name for r in rows)
            p.remaining=round(max(0,p.sqm/10000-n/2),5)
            outlines.append(json.loads(p.boundary.geojson))
    partners=Partner.objects.defer('logo').order_by('name')
    if not managed or not owner(request.user):
        partners=partners.filter(approved=True)
    return page(request,'home',title=title,managed=managed,partner=partner,sites=sites,
                partners=partners,rows=rows,summary=totals(rows),outlines=outlines,formats=['csv','geojson','pdf'])


def detail(request,pk):
    managed=request.GET.get('manage')=='1'
    sites=projects(request.user,managed)
    c=get_object_or_404(Cluster,pk=pk,project__in=sites)
    if not managed and not c.published:
        raise Http404
    history=c.adoptions.select_related('partner').order_by('-start')
    visits=c.visits.all()
    if not managed:
        history=history.filter(partner__approved=True)
        visits=visits.filter(published=True)
    return page(request,'detail',title=c.code,managed=managed,c=c,history=history,visits=visits,
                active=c.adoptions.filter(end=None).exists(),
                rows=inventory(sites,managed,cluster_id=c.pk),outlines=[])


def image(request,kind,pk):
    if kind=='logo':
        obj=get_object_or_404(Partner,pk=pk)
        if not obj.approved and not owner(request.user):
            raise Http404
        data=obj.logo
    elif kind=='proof':
        if not owner(request.user):
            raise PermissionDenied
        data=get_object_or_404(Adoption,pk=pk).proof
    elif kind=='photo':
        v=get_object_or_404(Visit,pk=pk)
        if not (v.published and v.cluster.published and v.cluster.project.published):
            get_object_or_404(projects(request.user,True),pk=v.cluster.project_id)
        data=v.photo
    else:
        raise Http404
    if not data:
        raise Http404
    return HttpResponse(bytes(data),content_type='image/png' if kind=='logo' else 'image/jpeg')


def check_visit(c,d):
    visits=list(c.visits.all())
    if visits and d['date']<visits[-1].date:
        raise ValidationError('Record visits in date order.')
    planted=sum(sum(v.species.values()) for v in visits if v.kind=='plant')
    if d['kind']=='inspect' and (not planted or d['alive']>planted):
        raise ValidationError(f'Inspect an existing planting. Maximum original trees: {planted}.')
    if d['kind']=='replace' and not planted:
        raise ValidationError('Record original planting first.')


FORMS={'site':forms.SiteForm,'shape':forms.ShapeForm,'partner':forms.PartnerForm,
       'adopt':forms.AdoptForm,'end':forms.EndForm,'visit':forms.VisitForm,'team':forms.TeamForm}


@transaction.atomic
def edit(request,action,pk=0):
    if action not in FORMS:
        raise Http404
    if action!='visit' and not owner(request.user):
        raise PermissionDenied
    sites=projects(request.user,True)
    obj=None
    kwargs={}
    shapes=[]
    outline=None
    if action=='partner':
        if pk:
            obj=get_object_or_404(Partner,pk=pk)
            kwargs['instance']=obj
    elif action=='team':
        obj=get_object_or_404(sites,pk=pk)
    elif action!='site':
        obj=get_object_or_404(Cluster.objects.select_for_update(),pk=pk,project__in=sites)
        if action=='shape':
            outline=json.loads(obj.project.boundary.geojson)
            kwargs['initial']={'geometry':obj.shape.geojson}
            shapes=[json.loads(s.geojson) for s in obj.project.clusters.exclude(pk=pk).values_list('shape',flat=True)]
    form=FORMS[action](request.POST,request.FILES,**kwargs) if request.method=='POST' else FORMS[action](**kwargs)
    if form.is_valid():
        d=form.cleaned_data
        try:
            with transaction.atomic():
                if action=='site':
                    gis.create_site(d['name'],gis.parse(d['geometry']))
                elif action=='shape':
                    g=gis.parse(d['geometry'])
                    if d['fit'] and gis.area(g)>gis.UNIT:
                        g=gis.cut(g,gis.UNIT)[0]
                    gis.reshape(obj,g)
                elif action=='partner':
                    p=form.save(commit=False)
                    if d['picture']:
                        p.logo=d['picture']
                    p.save()
                elif action=='team':
                    users=get_user_model().objects.filter(email__iexact=d['email'],is_active=True)
                    if users.count()!=1:
                        raise ValidationError('Use the email of one active, registered account.')
                    member=users.get()
                    if d['action']=='grant':
                        obj.managers.add(member)
                    else:
                        obj.managers.remove(member)
                    return redirect(request.path)
                elif action=='adopt':
                    if obj.adoptions.filter(end=None).exists() or obj.adoptions.filter(end__gte=d['start']).exists():
                        raise ValidationError('End the previous adoption before this start date.')
                    Adoption.objects.create(cluster=obj,author=request.user,**d)
                elif action=='end':
                    a=get_object_or_404(obj.adoptions,end=None)
                    if d['end']<a.start:
                        raise ValidationError('End date precedes adoption.')
                    a.end=d['end']
                    a.save(update_fields=['end'])
                else:
                    check_visit(obj,d)
                    Visit.objects.create(cluster=obj,author=request.user,**d)
            if isinstance(obj,Cluster):
                return redirect(f'{ROOT}clusters/{pk}/?manage=1')
            return redirect(ROOT+'?manage=1')
        except ValidationError as e:
            form.add_error(None,e)
        except IntegrityError:
            form.add_error(None,'This name or assignment already exists.')
    return page(request,'edit',title={'site':'New planting project','shape':'Edit cluster boundary',
        'team':'Project team','partner':'Partner profile','adopt':'Assign partner','end':'End adoption',
        'visit':'Record fieldwork'}[action],action=action,obj=obj,form=form,managed=True,
        shapes=shapes,outline=outline,rows=[],outlines=[])


@require_POST
@transaction.atomic
def publish(request,kind,pk):
    if not owner(request.user):
        raise PermissionDenied
    model={'project':Project,'cluster':Cluster,'visit':Visit}.get(kind)
    if not model:
        raise Http404
    obj=get_object_or_404(model.objects.select_for_update(),pk=pk)
    state=request.POST.get('publish')=='yes'
    if kind=='visit':
        # Only publish a chronological prefix, so inspections never lose their baseline.
        for v in obj.cluster.visits.all():
            if (v.date,v.pk)<=(obj.date,obj.pk) if state else (v.date,v.pk)>=(obj.date,obj.pk):
                v.published=state
                v.save(update_fields=['published'])
    else:
        obj.published=state
        obj.save(update_fields=['published'])
        if kind=='project':
            obj.clusters.update(published=state)
    if kind=='project':
        return redirect(ROOT+'?manage=1')
    return redirect(f'{ROOT}clusters/{obj.cluster_id if kind=="visit" else pk}/?manage=1')

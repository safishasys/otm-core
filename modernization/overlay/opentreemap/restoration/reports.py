import csv
import io
import json
from PIL import Image, ImageDraw, ImageFont
from django.http import HttpResponse, JsonResponse
from django.db.models import Prefetch
from .models import Adoption, Cluster, Visit


def inventory(projects, managed=False, partner=None, *, cluster_id=None):
    qs = Cluster.objects.filter(project__in=projects).select_related('project')
    if cluster_id is not None:
        qs = qs.filter(pk=cluster_id)
    visits = Visit.objects.defer('photo')
    if not managed:
        qs = qs.filter(published=True,project__published=True)
        visits = visits.filter(published=True)
    qs = qs.prefetch_related(
        Prefetch('visits',queryset=visits),
        Prefetch('adoptions',queryset=Adoption.objects.filter(end=None).defer('proof').select_related('partner').defer('partner__logo')))
    result = []
    for c in qs.order_by('pk'):
        a = next(iter(c.adoptions.all()),None)
        if partner and (not a or a.partner_id!=partner.pk):
            continue
        visible = a and (managed or a.partner.approved)
        planted = replacements = 0
        alive = None
        for v in c.visits.all():
            if v.kind=='plant':
                planted += sum(v.species.values())
                alive = None
            elif v.kind=='replace':
                replacements += sum(v.species.values())
            elif v.kind=='inspect':
                alive = v.alive
        status = 'Monitored' if alive is not None else 'Planted' if planted else 'Adopted' if a else 'Available'
        props = dict(code=c.code,project=c.project.name,hectares=0.5,status=status,
                     partner=a.partner.name if visible else ('Undisclosed' if a else ''),
                     partner_url='/restoration/partners/'+a.partner.slug+'/' if visible and a.partner.approved else '',
                     adopted=bool(a),planted=planted,replacements=replacements,alive=alive,
                     survival=round(100*alive/planted,1) if planted and alive is not None else None,
                     url=f'/restoration/clusters/{c.pk}/'+('?manage=1' if managed else ''))
        result.append(dict(type='Feature',geometry=json.loads(c.shape.geojson),properties=props))
    return result


def totals(rows):
    data = [r['properties'] for r in rows]
    inspected = [d for d in data if d['alive'] is not None]
    basis = sum(d['planted'] for d in inspected)
    return dict(clusters=len(data),adopted=sum(d['adopted'] for d in data)/2,
                planted=sum(d['planted'] for d in data),replacements=sum(d['replacements'] for d in data),
                survival=round(sum(d['alive'] for d in inspected)*100/basis,1) if basis else None,
                inspected=len(inspected))


def export(kind,rows,title):
    if kind=='geojson':
        response=JsonResponse(dict(type='FeatureCollection',features=rows),content_type='application/geo+json')
    elif kind=='csv':
        response=HttpResponse(content_type='text/csv; charset=utf-8')
        writer=csv.writer(response)
        keys='code project hectares status partner planted replacements alive survival'.split()
        writer.writerow(keys)
        for row in rows:
            values=[row['properties'][key] for key in keys]
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in values])
    else:
        summary=totals(rows)
        font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',22)
        def pages():
            for i in range(0,max(1,len(rows)),16):
                im=Image.new('RGB',(1240,1754),'white')
                draw=ImageDraw.Draw(im)
                draw.rectangle((0,0,1240,165),fill='#006738')
                def line(y,s,color='#303035'):
                    draw.text((62,y),s,font=font,fill=color)
                line(38,'CLIMATE CARE    /    RESTORATION     •     '+str(i//16+1),'white')
                line(95,title[:74],'white')
                line(205,f"{summary['adopted']} ha adopted    /    {summary['planted']} planted    /    {summary['replacements']} replacements")
                survival=summary['survival']
                line(250,'Original tree survival on inspected clusters: '+('Pending' if survival is None else f'{survival}%'))
                line(305,'Current portfolio · each cluster covers 0.5 ha · individual tree inventory excluded')
                for j,r in enumerate(rows[i:i+16]):
                    p=r['properties']
                    y=380+82*j
                    line(y,f"{p['code']}   {p['project'][:30]}   {p['partner'][:30]}",'#006738')
                    line(y+32,f"{p['status']}    /    {p['planted']} planted    /    {p['replacements']} replacements    /    {p['alive'] if p['alive'] is not None else '—'} alive")
                yield im
        stream=io.BytesIO()
        images=pages()
        next(images).save(stream,'PDF',resolution=150,save_all=True,append_images=images)
        response=HttpResponse(stream.getvalue(),content_type='application/pdf')
    response['Content-Disposition']='attachment; filename="restoration.'+kind+'"'
    return response

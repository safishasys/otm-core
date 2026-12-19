import io
from PIL import Image, ImageOps
from django import forms
from django.utils import timezone
from .models import Partner, Visit


def today():
    return timezone.localdate() if timezone.is_aware(timezone.now()) else timezone.now().date()


class PastDate(forms.DateField):
    def __init__(self, **kwargs):
        super().__init__(initial=today, widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'),**kwargs)

    def validate(self,value):
        super().validate(value)
        if value and value>today():
            raise forms.ValidationError('Use today or a past date.')


class Picture(forms.ImageField):
    def __init__(self,**kwargs):
        super().__init__(required=False,**kwargs)

    def clean(self,*args,**kwargs):
        f = super().clean(*args,**kwargs)
        if not f:
            return None
        if f.size>10*1024**2 or f.image.width*f.image.height>24000000:
            raise forms.ValidationError('Maximum 10 MB and 24 megapixels.')
        try:
            im = ImageOps.exif_transpose(Image.open(f))
            im.thumbnail((1500,1500))
            out = io.BytesIO()
            im.convert('RGBA').save(out,'PNG') if self.label=='Logo' else im.convert('RGB').save(out,'JPEG',quality=85)
            return out.getvalue()
        except (OSError,ValueError):
            raise forms.ValidationError('Cannot read this picture.')


class SiteForm(forms.Form):
    name = forms.CharField(max_length=120,label='Project name')
    geometry = forms.CharField(widget=forms.HiddenInput,max_length=500000)


class ShapeForm(forms.Form):
    geometry = forms.CharField(widget=forms.HiddenInput,max_length=500000)
    fit = forms.BooleanField(required=False,label='Fit half hectare inside this outline')


class PartnerForm(forms.ModelForm):
    picture = Picture(label='Logo')
    class Meta:
        model = Partner
        fields = ['name','slug','description','website','approved']
        labels = {'slug':'Public link name','approved':'Approve profile for public display'}


class AdoptForm(forms.Form):
    partner = forms.ModelChoiceField(Partner.objects.order_by('name'))
    start = PastDate(label='Adoption date')
    reference = forms.CharField(max_length=250,required=False,label='Private agreement reference')
    proof = Picture(label='Private supporting image')


class EndForm(forms.Form):
    end = PastDate(label='Last sponsored day')


class VisitForm(forms.Form):
    kind = forms.ChoiceField(choices=Visit.TYPES)
    date = PastDate()
    species = forms.CharField(required=False,widget=forms.Textarea(attrs={'rows':4,'placeholder':'African olive, 120\nCroton, 80'}),
                              label='Planting only · one species and quantity per line')
    alive = forms.IntegerField(min_value=0,required=False,label='Inspection only · original trees still alive')
    notes = forms.CharField(required=False,max_length=1500,widget=forms.Textarea(attrs={'rows':3}),label='Public notes')
    photo = Picture(label='Field photo')

    def clean(self):
        d = super().clean()
        raw = d.get('species','')
        counts = {}
        if d.get('kind') in ['plant','replace']:
            for row in raw.splitlines():
                if not row.strip():
                    continue
                name,_,num = row.rpartition(',')
                name = name.strip()
                if not name or len(name)>100 or not num.strip().isascii() or not num.strip().isdigit() or len(num.strip())>7 or int(num)<1:
                    raise forms.ValidationError('Enter each line as species, positive quantity.')
                counts[name] = counts.get(name,0)+int(num)
            if not counts:
                raise forms.ValidationError('Enter the species and quantities planted.')
        elif raw:
            raise forms.ValidationError('Species quantities belong to planting or replacement records.')
        if (d.get('kind')=='inspect') != (d.get('alive') is not None):
            raise forms.ValidationError('Enter survivors for inspections only.')
        d['species'] = counts
        return d


class TeamForm(forms.Form):
    email = forms.EmailField(label='Registered team member email')
    action = forms.ChoiceField(choices=[('grant','Grant project access'),('remove','Remove project access')])

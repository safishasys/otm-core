"""Generate the Python 3 working tree without editing the live Python 2 source."""
import ast
import re
from pathlib import Path
from fissix.refactor import RefactoringTool, get_fixers_from_package

root = Path('opentreemap')
out = Path('tmp/vps-port/opentreemap')
tool = RefactoringTool([f for f in get_fixers_from_package('fissix.fixes')
                        if not f.endswith(('.fix_import', '.fix_next'))])


def port(source, path):
    code = str(tool.refactor_string(source + '\n', str(path)))
    for before, after in (
        ('django.core.urlresolvers','django.urls'),
        ('ugettext','gettext'), ('ungettext','ngettext'),
        ('__unicode__','__str__'),
        ('.is_authenticated()', '.is_authenticated'),
        ('.is_anonymous()', '.is_anonymous'),
        ('django.conf.urls import include, url','django.urls import include, re_path as url'),
        ('django.conf.urls import url, include','django.urls import include, re_path as url'),
        ('django.conf.urls import url','django.urls import re_path as url'),
        ('django.conf.urls import include','django.urls import include'),
        ('force_text', 'force_str'), ('smart_text','smart_str'),
        ('import psycopg2', 'import psycopg as psycopg2'),
        ('from psycopg2.', 'from psycopg.'),
        ("'captcha',","'django_recaptcha',"),
        ('from captcha.', 'from django_recaptcha.'),
        ('models.GeoManager', 'models.Manager'),
        ('from django.views.i18n import javascript_catalog','from django.views.i18n import JavaScriptCatalog'),
        ('javascript_catalog, js_i18n_info_dict','JavaScriptCatalog.as_view(**js_i18n_info_dict)'),
        ('from django.contrib.auth.views import logout\n','from django.contrib.auth.views import LogoutView\n'),
        ("logout, {'next_page': '/'}","LogoutView.as_view(next_page='/'), name='auth_logout'"),
        ("'django.views.i18n.javascript_catalog'", "'javascript_catalog'"),
        ("'CELERY_TASK_SERIALIZER = '", "'CELERY_TASK_SERIALIZER = '"),
        ("CELERY_TASK_SERIALIZER = 'pickle'", "CELERY_TASK_SERIALIZER = 'json'"),
        ("CELERY_ACCEPT_CONTENT = ['pickle', 'application/json']", "CELERY_ACCEPT_CONTENT = ['json']"),
    ):
        code = code.replace(before,after)
    code = re.sub(r'(?m)^from collections import (Mapping|Iterable|MutableMapping|Sequence)$',r'from collections.abc import \1',code)
    # Django's implicit pre-2.0 foreign key behavior was CASCADE.
    lines = code.splitlines(keepends=True)
    insertions = []
    for node in ast.walk(ast.parse(code)):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ('ForeignKey','OneToOneField') and len(node.args)<2 and not any(k.arg=='on_delete' for k in node.keywords):
            line = node.end_lineno - 1
            pos = node.end_col_offset - 1
            prefix = '' if code.splitlines()[line][:pos].rstrip().endswith(',') or not lines[line][:pos].strip() else ', '
            insertions.append((line,pos,prefix+'on_delete=models.CASCADE'))
    for line,pos,addition in sorted(insertions,reverse=True):
        lines[line] = lines[line][:pos] + addition + lines[line][pos:]
    return ''.join(lines)


if __name__ == '__main__':
    for path in root.rglob('*.py'):
        if path.name == 'local_settings.py':
            continue
        target = out / path.relative_to(root)
        target.parent.mkdir(exist_ok=True,parents=True)
        result = port(path.read_text(encoding='utf8'),path)
        ast.parse(result, filename=str(path))
        target.write_text(result,encoding='utf8',newline='\n')

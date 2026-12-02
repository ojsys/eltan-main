"""A small server-side adapter for Inertia.js (protocol v2).

Django keeps the URLs, the permission checks and the form validation. A view
that used to render a template calls ``render_page`` instead, naming a React
page component and handing it the data it needs as props:

    return render_page(request, 'Public/About', {'leaders': [...]}, title='About')

The first visit gets a full HTML document (frontend/app.html) with the page
data in it; React boots from there. Every later visit made by the Inertia
router sends ``X-Inertia: true`` and gets the same page object back as JSON,
so navigating feels instant and the shell (navbar, footer) never reloads.

Written here rather than taken from the inertia-django package because that
package needs Django 5.2, and this project runs 5.0 on shared hosting.
"""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.core.serializers.json import DjangoJSONEncoder
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.utils.http import url_has_allowed_host_and_scheme

MANIFEST = Path(__file__).resolve().parent / 'static' / 'frontend' / 'bundle' / '.vite' / 'manifest.json'


def vite_dev_server():
    """The Vite dev server's URL while developing with hot reload, else ''."""
    return getattr(settings, 'VITE_DEV_SERVER', '') if settings.DEBUG else ''


@lru_cache(maxsize=1)
def _manifest_version(mtime):
    return hashlib.md5(MANIFEST.read_bytes()).hexdigest()[:12]


def asset_version():
    """Changes whenever a new bundle is built.

    The browser sends back the version it booted with. When that no longer
    matches, the visit becomes a full page load so nobody keeps running
    yesterday's JavaScript against today's pages.
    """
    if vite_dev_server() or not MANIFEST.exists():
        return ''
    return _manifest_version(MANIFEST.stat().st_mtime)


def is_inertia(request):
    return request.headers.get('X-Inertia') == 'true'


class PropsEncoder(DjangoJSONEncoder):
    """Dates, decimals and UUIDs as JSON; ImageField/FileField values as URLs."""

    def default(self, o):
        if hasattr(o, 'url') and hasattr(o, 'name'):
            try:
                return o.url if o.name else None
            except ValueError:
                return None
        return super().default(o)


def _shared_props(request):
    from .props import shared

    return shared(request)


def _resolve(value):
    return value() if callable(value) else value


def render_page(request, component, props=None, *, title=None, description=None, status=200, noindex=False,
                image=None, canonical=None, head=''):
    """Render React page ``component`` (a path under frontend/src/pages) with ``props``.

    ``title`` and ``description`` are written into the first HTML response for
    search engines and link previews; React keeps them up to date afterwards.
    ``head`` is trusted, server-rendered HTML for the first response's <head>
    (citation metadata for Google Scholar, say), never anything a user typed.
    Callable props are only evaluated when they are sent, so a partial reload
    (``router.reload({only: [...]})``) skips the expensive ones.
    """
    merged = {**_shared_props(request), **(props or {})}
    merged.setdefault('errors', {})
    if title:
        merged['meta'] = {'title': title, 'description': description or ''}

    partial = request.headers.get('X-Inertia-Partial-Data')
    if partial and request.headers.get('X-Inertia-Partial-Component') == component:
        wanted = {key.strip() for key in partial.split(',')} | {'errors', 'flash'}
        merged = {key: value for key, value in merged.items() if key in wanted}

    page = {
        'component': component,
        'props': {key: _resolve(value) for key, value in merged.items()},
        'url': request.get_full_path(),
        'version': asset_version(),
        'encryptHistory': False,
        'clearHistory': False,
    }
    if is_inertia(request):
        if request.method == 'GET' and request.headers.get('X-Inertia-Version', '') != page['version']:
            return location(request, request.get_full_path())
        response = JsonResponse(page, encoder=PropsEncoder, status=status)
        response['X-Inertia'] = 'true'
    else:
        response = render(request, 'frontend/app.html', {
            'page_json': json.dumps(page, cls=PropsEncoder),
            'page_title': title,
            'page_description': description,
            'noindex': noindex,
            'og_image': image,
            'canonical': canonical,
            'head': head,
        }, status=status)
    response['Vary'] = 'X-Inertia'
    # Tests read what the page was given without parsing HTML.
    response.inertia = page
    return response


def location(request, url):
    """Leave the React app for ``url`` with a full page load.

    Use it to send someone to a page that is still a Django template (the
    dashboard, payments). An ordinary redirect would come back to the Inertia
    router as HTML it cannot show.
    """
    if is_inertia(request):
        response = HttpResponse(status=409)
        response['X-Inertia-Location'] = url
        return response
    return HttpResponseRedirect(url)


def safe_next(request, fallback):
    """The ``next`` URL from the query or form, if it points at this site."""
    target = request.POST.get('next') or request.GET.get('next') or ''
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return target
    return fallback


def form_errors(form):
    """A bound form's errors as {field: first message}; ``__all__`` for the form."""
    if not form.is_bound:
        return {}
    return {field: str(errs[0]) for field, errs in form.errors.items()}


def flash(request):
    """Django messages as a list for the toast area. Reading them consumes them."""
    return [{'level': message.tags.split()[-1] if message.tags else 'info', 'text': str(message)}
            for message in messages.get_messages(request)]


def csrf(request):
    return get_token(request)

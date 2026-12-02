"""``{% vite_assets %}``: the script and stylesheet tags for the React bundle.

In development with ``VITE_DEV_SERVER`` set (and DEBUG on) the tags point at
the Vite dev server for hot reload. Otherwise they come from the built
manifest, which ``npm run build`` writes and collectstatic serves.
"""
import json
from functools import lru_cache

from django import template
from django.templatetags.static import static
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from frontend.inertia import MANIFEST, vite_dev_server

register = template.Library()

ENTRY = 'src/main.jsx'
BUNDLE = 'frontend/bundle/'


@lru_cache(maxsize=4)
def _manifest(mtime):
    return json.loads(MANIFEST.read_text())


def _css_for(manifest, key, seen):
    """The entry's CSS plus that of the chunks it imports statically."""
    if key in seen:
        return []
    seen.add(key)
    chunk = manifest[key]
    files = list(chunk.get('css', []))
    for child in chunk.get('imports', []):
        files += _css_for(manifest, child, seen)
    return files


@register.simple_tag
def vite_assets():
    dev = vite_dev_server()
    if dev:
        dev = dev.rstrip('/')
        return format_html(
            '<script type="module">'
            'import RefreshRuntime from "{0}/@react-refresh";'
            'RefreshRuntime.injectIntoGlobalHook(window);'
            'window.$RefreshReg$ = () => {{}}; window.$RefreshSig$ = () => (type) => type;'
            'window.__vite_plugin_react_preamble_installed__ = true;'
            '</script>'
            '<script type="module" src="{0}/@vite/client"></script>'
            '<script type="module" src="{0}/{1}"></script>',
            dev, ENTRY,
        )
    if not MANIFEST.exists():
        return mark_safe('<!-- React bundle missing: run "npm run build" in frontend/ -->')
    manifest = _manifest(MANIFEST.stat().st_mtime)
    entry = manifest[ENTRY]
    css = format_html_join('', '<link rel="stylesheet" href="{}">',
                           ((static(BUNDLE + path),) for path in _css_for(manifest, ENTRY, set())))
    preload = format_html_join('', '<link rel="modulepreload" href="{}">',
                               ((static(BUNDLE + manifest[key]['file']),) for key in entry.get('imports', [])))
    script = format_html('<script type="module" src="{}"></script>', static(BUNDLE + entry['file']))
    return css + preload + script

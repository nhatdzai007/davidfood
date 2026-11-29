import re
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()
PATH = re.compile(r'(?<![\w/.])(/[a-z0-9][a-z0-9\-/]*/)')


@register.filter
def linkpaths(text):
    """Escape a message and turn internal paths such as /mon-an/pho-bo/ into links (same rule as messages.js)."""
    return mark_safe(PATH.sub(r'<a href="\1">\1</a>', escape(text)).replace('\n', '<br>'))

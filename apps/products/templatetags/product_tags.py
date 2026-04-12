from django import template

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """Get a value from a dict using a variable key. Returns — if missing."""
    if not isinstance(dictionary, dict):
        return '—'
    return dictionary.get(key, '—')


@register.inclusion_tag('components/spec_icon.html')
def spec_icon(icon_name):
    """Renders the correct SVG icon for a spec pill."""
    return {'icon': icon_name}


@register.filter
def format_price(value):
    """Format an integer price with commas. e.g. 125000 → 1,25,000"""
    try:
        value = int(value)
        # Bengali number format: 1,25,000 style
        s = str(value)
        if len(s) <= 3:
            return s
        # Last 3 digits, then groups of 2
        result = s[-3:]
        s = s[:-3]
        while s:
            result = s[-2:] + ',' + result
            s = s[:-2]
        return result.lstrip(',')
    except (ValueError, TypeError):
        return str(value)


@register.filter
def subtract(value, arg):
    """Subtract arg from value. Used for savings calculation."""
    try:
        return int(value) - int(arg)
    except (ValueError, TypeError):
        return 0


@register.simple_tag
def query_params(request, **kwargs):
    """
    Build a query string preserving existing params and overriding with kwargs.
    Usage: {% query_params request page=2 sort='price_asc' %}
    """
    params = request.GET.copy()
    for key, value in kwargs.items():
        if value is None or value == '':
            params.pop(key, None)
        else:
            params[key] = value
    return params.urlencode()

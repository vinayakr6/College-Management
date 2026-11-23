from django import template

register = template.Library()


@register.filter(name='dict_get')
def dict_get(dictionary, key):
    """Safely retrieves a value from a dictionary."""
    if isinstance(dictionary, dict):
        return dictionary.get(str(key), '')
    return ''


@register.filter(name='dict_lookup')
def dict_lookup(dictionary, key):
    """Safely retrieves a value from a dictionary."""
    if isinstance(dictionary, dict):
        return dictionary.get(str(key))
    return None

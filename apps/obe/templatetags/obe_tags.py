from django import template

register = template.Library()


@register.filter(name='dict_lookup')
def dict_lookup(dictionary, key):
    """
    Safely retrieves value from dictionary or returns None if not found or dict is None.
    Usage: {{ my_dict|dict_lookup:my_key }}
    """
    if isinstance(dictionary, dict):
        return dictionary.get(str(key))
    return None

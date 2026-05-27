from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key, [])

@register.filter
def smart_course_name(value, limit=23):
    if not value:
        return ""

    value = str(value)

    # Show full name normally
    if len(value) <= int(limit):
        return value

    # Convert long names to acronym
    words = value.split()

    # Ignore tiny connector words if you want
    ignore = {"of", "and", "in", "for", "to", "the"}

    acronym = "".join(
        word[0].upper()
        for word in words
        if word.lower() not in ignore
    )

    return acronym
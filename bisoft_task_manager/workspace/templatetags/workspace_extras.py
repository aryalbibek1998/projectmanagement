from django import template
from workspace.rich_text import render_rich_text

register = template.Library()


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except Exception:
        return None


@register.filter
def avatar_url(user):
    if not user:
        return ""
    try:
        if user.profile.profile_picture:
            return user.profile.profile_picture.url
    except Exception:
        return ""
    return ""


@register.filter
def initials(user):
    if not user:
        return "?"
    first = (getattr(user, "first_name", "") or "").strip()
    last = (getattr(user, "last_name", "") or "").strip()
    if first or last:
        return f"{first[:1]}{last[:1]}".upper()
    username = (getattr(user, "username", "") or "?").strip()
    return username[:1].upper()


@register.filter
def rich_text(value):
    return render_rich_text(value)

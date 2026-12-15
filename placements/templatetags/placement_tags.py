from django import template

register = template.Library()


@register.filter
def lakh(value):
    """8.50 becomes ₹8.5 lakh."""
    return "–" if value is None else f"₹{float(value):.2f}".rstrip("0").rstrip(".") + " lakh"


@register.simple_tag(takes_context=True)
def keep_filters(context, page):
    """The address of another page of results, with the current search kept."""
    query = context["request"].GET.copy()
    query["page"] = page
    return "?" + query.urlencode()


@register.filter
def widget(field):
    return field.field.widget.__class__.__name__

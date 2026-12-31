from typing import Any, cast

from django import template
from django.http import HttpRequest
from django.utils.html import format_html

from src.workshops.utils.pagination import PAGE_SIZES

register = template.Library()


@register.inclusion_tag("pagination.html", takes_context=True)
def pagination(context: dict[str, Any], objects: Any) -> dict[str, Any]:
    # needed in set_page_query that's only called from 'pagination.html'
    request = context["request"]
    return {"objects": objects, "request": request}


@register.simple_tag(takes_context=True)
def set_page_query(context: dict[str, Any], page: Any) -> str:
    query = cast(HttpRequest, context["request"]).GET.copy()
    query["page"] = str(page)
    return query.urlencode()


@register.inclusion_tag("includes/page_size.html", takes_context=True)
def page_size(context: dict[str, Any], objects: Any, form_id: str = "filter-form") -> dict[str, Any]:
    """Select for changing number of items per page. It's sent along with the form with ID `form_id`,
    by default the filters in the sidebar."""
    request = cast(HttpRequest, context["request"])
    current = "all" if request.GET.get("items_per_page") == "all" else objects.paginator.per_page
    # keep a custom size provided in the URL
    sizes = PAGE_SIZES if current in PAGE_SIZES else (*PAGE_SIZES, current)
    return {"sizes": sizes, "current": current, "form_id": form_id}


def sort_direction(context: dict[str, Any], name: str) -> str:
    """Direction in which the list is currently sorted by `name`, empty if it's not."""
    order_by = cast(HttpRequest, context["request"]).GET.get("order_by", "")
    return {name: "ascending", f"-{name}": "descending"}.get(order_by, "")


@register.simple_tag(takes_context=True)
def aria_sort(context: dict[str, Any], name: str) -> str:
    """Attribute for table header cell containing `sort_link`."""
    direction = sort_direction(context, name)
    return format_html('aria-sort="{}"', direction) if direction else ""


@register.inclusion_tag("includes/sort_link.html", takes_context=True)
def sort_link(context: dict[str, Any], name: str, label: str) -> dict[str, Any]:
    """Link sorting the list by `name`, one of the values accepted by `order_by` filter. If the list is already
    sorted by `name`, the link reverses the order."""
    direction = sort_direction(context, name)
    query = cast(HttpRequest, context["request"]).GET.copy()
    query["order_by"] = f"-{name}" if direction == "ascending" else name
    query.pop("page", None)  # different items are on that page after sorting
    return {"query": query.urlencode(), "label": label, "direction": direction}

import django_filters
from django.db.models import F, Value
from django.db.models.functions import NullIf
from django.forms import widgets

from src.emails.models import EmailTemplate, ScheduledEmail
from src.workshops.fields import TomSelectWidget
from src.workshops.filters import AMYFilterSet, ColumnOrderingFilter


class EmailTemplateFilter(AMYFilterSet):
    name = django_filters.CharFilter(lookup_expr="icontains")
    signal = django_filters.CharFilter(lookup_expr="icontains")
    from_header = django_filters.CharFilter(lookup_expr="icontains")
    subject = django_filters.CharFilter(lookup_expr="icontains")
    body = django_filters.CharFilter(lookup_expr="icontains")

    order_by = django_filters.OrderingFilter(
        fields=(
            "name",
            "signal",
        ),
    )

    class Meta:
        model = EmailTemplate
        fields = [
            "name",
            "active",
            "signal",
            "from_header",
            "subject",
            "body",
        ]


class ScheduledEmailFilter(AMYFilterSet):
    name = django_filters.CharFilter(
        field_name="template__name",
        lookup_expr="icontains",
        label="Name",
    )
    template = django_filters.ModelChoiceFilter(
        queryset=EmailTemplate.objects.order_by("name"),
        label="Template",
        widget=TomSelectWidget,
    )
    scheduled_after = django_filters.DateFilter(
        field_name="scheduled_at",
        lookup_expr="date__gte",
        label="Scheduled on or after",
    )
    scheduled_before = django_filters.DateFilter(
        field_name="scheduled_at",
        lookup_expr="date__lte",
        label="Scheduled on or before",
    )
    subject = django_filters.CharFilter(lookup_expr="icontains")

    # Set by links in the table header. Hidden input keeps the order when filters are applied.
    order_by = ColumnOrderingFilter(
        columns={
            "template__name": (F("template__name"),),
            "state": (F("state"),),
            "scheduled_at": (F("scheduled_at"),),
            "to_header": (NullIf("to_header", Value([], output_field=ScheduledEmail._meta.get_field("to_header"))),),
            "from_header": (F("from_header"),),
            "subject": (F("subject"),),
        },
        widget=widgets.HiddenInput,
    )

    class Meta:
        model = ScheduledEmail
        fields = [
            "name",
            "template",
            "state",
            "scheduled_after",
            "scheduled_before",
            "subject",
        ]

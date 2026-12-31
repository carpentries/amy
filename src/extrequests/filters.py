import re
from datetime import date
from typing import Any

import django_filters
from crispy_forms.layout import Layout
from django.db.models import Case, Exists, F, Func, OuterRef, Q, QuerySet, Subquery, Value, When
from django.db.models.functions import NullIf
from django.forms import widgets
from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from src.extrequests.models import SelfOrganisedSubmission, WorkshopInquiryRequest
from src.extrequests.utils import get_event_id_from_pretix_or_eventbrite_url_or_return_input
from src.offering.models import Benefit
from src.workshops.fields import TomSelectWidget
from src.workshops.filters import (
    AllCountriesFilter,
    AMYFilterSet,
    ContinentFilter,
    ForeignKeyAllValuesFilter,
    NamesOrderingFilter,
    StateFilterSet,
)
from src.workshops.forms import BootstrapHelperFilter
from src.workshops.models import Curriculum, Person, Task, TrainingRequest, WorkshopRequest

# ------------------------------------------------------------
# TrainingRequest related filter and filter methods
# ------------------------------------------------------------


class TrainingRequestFilter(AMYFilterSet):
    DEFAULT_FILTERS = "state=pa&matched=u"

    def __init__(self, data: MultiValueDict[str, str] | None = None, *args: Any, **kwargs: Any) -> None:
        # If no filters are set, use some default settings.
        # See https://github.com/carpentries/amy/issues/2314
        if not data:
            data = QueryDict(self.DEFAULT_FILTERS)

        super().__init__(data, *args, **kwargs)

    search = django_filters.CharFilter(
        label="Name or Email",
        method="filter_by_person",
    )

    benefit = django_filters.ModelChoiceFilter(
        label="Benefit",
        queryset=Benefit.objects.all(),
        to_field_name="id",
    )

    member_code = django_filters.CharFilter(
        field_name="member_code",
        lookup_expr="icontains",
        label="Member code",
    )

    eventbrite_id = django_filters.CharFilter(
        label="Eventbrite ID or URL",
        method="filter_eventbrite_id",
    )

    state = django_filters.ChoiceFilter(
        label="State",
        choices=(("pa", "Pending or accepted"),) + TrainingRequest.STATE_CHOICES,
        method="filter_training_requests_by_state",
    )

    matched = django_filters.ChoiceFilter(
        label="Is Matched?",
        choices=(
            ("", "Unknown"),
            ("u", "Unmatched"),
            ("p", "Matched trainee, unmatched training"),
            ("t", "Matched trainee and training"),
        ),
        method="filter_matched",
    )

    nonnull_manual_score = django_filters.BooleanFilter(
        label="Manual score applied",
        method="filter_non_null_manual_score",
        widget=widgets.CheckboxInput,
    )

    invalid_member_code = django_filters.BooleanFilter(
        label="Member code marked as invalid",
        method="filter_member_code_override",
        widget=widgets.CheckboxInput,
    )

    affiliation = django_filters.CharFilter(
        method="filter_affiliation",
    )

    location = django_filters.CharFilter(lookup_expr="icontains")

    order_by = NamesOrderingFilter(
        fields=(
            "created_at",
            "score_total",
        ),
    )

    class Meta:
        model = TrainingRequest
        fields = [
            "search",
            "benefit",
            "member_code",
            "invalid_member_code",
            "state",
            "matched",
            "affiliation",
            "location",
        ]

    def filter_matched(self, queryset: QuerySet[TrainingRequest], name: str, choice: str) -> QuerySet[TrainingRequest]:
        if choice == "":
            return queryset
        elif choice == "u":  # unmatched
            return queryset.filter(person__isnull=True)
        elif choice == "p":  # matched trainee, unmatched training
            return queryset.filter(person__isnull=False, tasks__isnull=True)
        else:  # choice == 't' <==> matched trainee and training
            # `tasks` is a many-to-many, so a request linked to two trainings would
            # otherwise come back twice.
            return queryset.filter(person__isnull=False, tasks__isnull=False).distinct()

    def filter_by_person(self, queryset: QuerySet[TrainingRequest], name: str, value: str) -> QuerySet[TrainingRequest]:
        if value == "":
            return queryset
        else:
            # 'Harry Potter' -> ['Harry', 'Potter']
            tokens = re.split(r"\s+", value)
            # Each token must match email address or github username or
            # personal, or family name.
            for token in tokens:
                queryset = queryset.filter(
                    Q(personal__icontains=token)
                    | Q(middle__icontains=token)
                    | Q(family__icontains=token)
                    | Q(email__icontains=token)
                    | Q(person__personal__icontains=token)
                    | Q(person__middle__icontains=token)
                    | Q(person__family__icontains=token)
                    | Q(person__email__icontains=token)
                )
            return queryset

    def filter_affiliation(
        self, queryset: QuerySet[TrainingRequest], name: str, affiliation: str
    ) -> QuerySet[TrainingRequest]:
        if affiliation == "":
            return queryset
        else:
            q = Q(affiliation__icontains=affiliation) | Q(person__affiliation__icontains=affiliation)
            return queryset.filter(q).distinct()

    def filter_training_requests_by_state(
        self, queryset: QuerySet[TrainingRequest], name: str, choice: str
    ) -> QuerySet[TrainingRequest]:
        if choice == "pa":
            return queryset.filter(state__in=["p", "a"])
        else:
            return queryset.filter(state=choice)

    def filter_non_null_manual_score(
        self, queryset: QuerySet[TrainingRequest], name: str, manual_score: bool
    ) -> QuerySet[TrainingRequest]:
        if manual_score:
            return queryset.filter(score_manual__isnull=False)
        return queryset

    def filter_member_code_override(
        self, queryset: QuerySet[TrainingRequest], name: str, only_overrides: bool
    ) -> QuerySet[TrainingRequest]:
        """If checked, only show requests where the member code has been
        marked as invalid. Otherwise, show all requests."""
        if only_overrides:
            return queryset.filter(member_code_override=True)
        return queryset

    def filter_eventbrite_id(
        self, queryset: QuerySet[TrainingRequest], name: str, value: str
    ) -> QuerySet[TrainingRequest]:
        """
        Returns the queryset filtered by an Eventbrite ID or URL.
        Events have multiple possible URLs which all contain the ID, so
        if a URL is used, the filter will try to extract and filter by the ID.
        If no ID can be found, the filter will use the original input.
        """

        try:
            # if input is an integer, assume it to be a partial or full Eventbrite ID
            int(value)
        except ValueError:
            # otherwise, try to extract an ID from the input
            value = get_event_id_from_pretix_or_eventbrite_url_or_return_input(value)

        return queryset.filter(event_registration_url__icontains=value)


class ColumnOrderingFilter(django_filters.OrderingFilter):
    """Ordering by columns of a table, where a column may show more than one field.

    Rows with no value in the column always go last. Order is unambiguous, otherwise the same row could show up
    on more than one page."""

    def __init__(self, *args: Any, columns: dict[str, tuple[F | Func | Subquery, ...]], **kwargs: Any) -> None:
        self.columns = columns
        super().__init__(*args, fields=tuple(columns), **kwargs)

    def filter(self, qs: QuerySet[Any], value: list[str] | None) -> QuerySet[Any]:
        ordering = []
        for param in filter(None, value or []):
            for expression in self.columns[param.removeprefix("-")]:
                ordering.append(
                    expression.desc(nulls_last=True) if param.startswith("-") else expression.asc(nulls_last=True)
                )
        return qs.order_by(*ordering, "pk")


class TrainingRequestListFilter(TrainingRequestFilter):
    """Filters for the page with training requests, which additionally has a search box and sortable columns."""

    # These don't narrow the list down the way sidebar filters do, so default filters should still be used.
    LIST_PARAMETERS = {"q", "order_by", "items_per_page", "page"}

    def __init__(self, data: MultiValueDict[str, str] | None = None, *args: Any, **kwargs: Any) -> None:
        if data and not data.keys() - self.LIST_PARAMETERS:
            defaults = QueryDict(self.DEFAULT_FILTERS, mutable=True)
            defaults.update(data)  # type: ignore[arg-type]
            data = defaults

        super().__init__(data, *args, **kwargs)

        # Search box and ordering are displayed next to the table instead of the sidebar.
        helper = BootstrapHelperFilter()
        helper.layout = Layout(*(name for name in self.form.fields if name not in self.LIST_PARAMETERS))  # type: ignore
        self.form.helper = helper  # type: ignore[attr-defined]
        for name in ("q", "order_by"):
            self.form.fields[name].widget.attrs["form"] = helper.form_id

    q = django_filters.CharFilter(
        label="Search",
        method="filter_by_table_contents",
        widget=widgets.SearchInput(
            attrs={
                "class": "form-control",
                "placeholder": "Name, email, code, affiliation…",
            }
        ),
    )

    order_by = ColumnOrderingFilter(  # type: ignore[assignment]
        columns={
            "firstname": (F("personal"), F("middle"), F("family")),
            "lastname": (F("family"), F("middle"), F("personal")),
            "benefit": (F("benefit__name"),),
            "member_code": (NullIf("member_code", Value("")),),
            "affiliation": (NullIf("affiliation", Value("")),),
            "location": (NullIf("location", Value("")),),
            "created_at": (F("created_at"),),
            "trainee": (F("person__personal"), F("person__middle"), F("person__family")),
            "training": (
                Subquery(
                    Task.objects.filter(training_requests=OuterRef("pk"))
                    .order_by("event__slug")
                    .values("event__slug")[:1]
                ),
            ),
            "score_total": (F("score_total"),),
            "state": (F("state"),),
        },
        widget=widgets.HiddenInput,
    )

    class Meta(TrainingRequestFilter.Meta):
        pass

    def filter_by_table_contents(
        self, queryset: QuerySet[TrainingRequest], name: str, value: str
    ) -> QuerySet[TrainingRequest]:
        """Find requests with every word from `value` present in any of the text columns."""
        columns = [
            "personal",
            "middle",
            "family",
            "email",
            "benefit__name",
            "member_code",
            "affiliation",
            "location",
            "person__personal",
            "person__middle",
            "person__family",
            "person__email",
            "person__affiliation",
        ]
        for word in value.split():
            condition = Q(
                Exists(Task.objects.filter(training_requests=OuterRef("pk"), event__slug__icontains=word)),
            )
            for column in columns:
                condition |= Q(**{f"{column}__icontains": word})
            queryset = queryset.filter(condition)
        return queryset


# ------------------------------------------------------------
# WorkshopRequest related filter and filter methods
# ------------------------------------------------------------


class WorkshopRequestFilter(AMYFilterSet, StateFilterSet):
    assigned_to = ForeignKeyAllValuesFilter(Person, widget=TomSelectWidget)
    country = AllCountriesFilter(widget=TomSelectWidget)
    continent = ContinentFilter(widget=TomSelectWidget, label="Continent")
    requested_workshop_types = django_filters.ModelMultipleChoiceFilter(
        label="Requested workshop types",
        queryset=Curriculum.objects.all(),
        widget=widgets.CheckboxSelectMultiple(),
    )
    unused_member_code = django_filters.BooleanFilter(
        label="Institution has an active member code but did not provide it",
        method="filter_unused_member_code",
        widget=widgets.CheckboxInput(),
    )

    order_by = django_filters.OrderingFilter(
        fields=("created_at",),
    )

    class Meta:
        model = WorkshopRequest
        fields = [
            "state",
            "assigned_to",
            "requested_workshop_types",
            "country",
        ]

    def filter_unused_member_code(
        self, queryset: QuerySet[WorkshopRequest], name: str, apply_filter: bool
    ) -> QuerySet[WorkshopRequest]:
        if apply_filter:
            # find requests where no member code was provided
            requests_without_code = queryset.filter(member_code="")

            # find requests where institution has an active membership
            # ideally compare to workshop dates, but fall back on today
            return requests_without_code.annotate(
                date_to_check=Case(
                    When(
                        preferred_dates__isnull=False,
                        then=F("preferred_dates"),
                    ),
                    default=date.today(),
                )
            ).filter(
                institution__memberships__agreement_end__gte=F("date_to_check"),
                institution__memberships__agreement_start__lte=F("date_to_check"),
            )
        return queryset


# ------------------------------------------------------------
# WorkshopInquiryRequest related filter and filter methods
# ------------------------------------------------------------


class WorkshopInquiryFilter(AMYFilterSet, StateFilterSet):
    assigned_to = ForeignKeyAllValuesFilter(Person, widget=TomSelectWidget)
    country = AllCountriesFilter(widget=TomSelectWidget)
    continent = ContinentFilter(widget=TomSelectWidget, label="Continent")
    requested_workshop_types = django_filters.ModelMultipleChoiceFilter(
        label="Requested workshop types",
        queryset=Curriculum.objects.all(),
        widget=widgets.CheckboxSelectMultiple(),
    )

    order_by = django_filters.OrderingFilter(
        fields=("created_at",),
    )

    class Meta:
        model = WorkshopInquiryRequest
        fields = [
            "state",
            "assigned_to",
            "requested_workshop_types",
            "country",
        ]


# ------------------------------------------------------------
# SelfOrganisedSubmission related filter and filter methods
# ------------------------------------------------------------


class SelfOrganisedSubmissionFilter(AMYFilterSet, StateFilterSet):
    assigned_to = ForeignKeyAllValuesFilter(Person, widget=TomSelectWidget)
    country = AllCountriesFilter(widget=TomSelectWidget)
    continent = ContinentFilter(widget=TomSelectWidget, label="Continent")
    workshop_types = django_filters.ModelMultipleChoiceFilter(
        label="Requested workshop types",
        queryset=Curriculum.objects.all(),
        widget=widgets.CheckboxSelectMultiple(),
    )

    order_by = django_filters.OrderingFilter(
        fields=("created_at",),
    )

    class Meta:
        model = SelfOrganisedSubmission
        fields = [
            "state",
            "assigned_to",
            "workshop_types",
            "workshop_format",
        ]

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, cast
from urllib.parse import urlencode

import pytz
from django import forms
from django.core.validators import EmailValidator, MaxLengthValidator, RegexValidator
from django.db import models
from django.forms.models import ModelChoiceIterator
from django.urls import reverse
from django.utils.safestring import SafeString, mark_safe

from src.workshops.consts import IATA_AIRPORTS, STR_LONG, STR_MED, airport_option_label

GHUSERNAME_MAX_LENGTH_VALIDATOR = MaxLengthValidator(
    39,
    message="Maximum allowed username length is 39 characters.",
)
# according to https://stackoverflow.com/q/30281026,
# GH username can only contain alphanumeric characters and
# hyphens (but not consecutive), cannot start or end with
# a hyphen, and can't be longer than 39 characters
GHUSERNAME_REGEX_VALIDATOR = RegexValidator(
    # regex inspired by above StackOverflow thread
    regex=r"^([a-zA-Z\d](?:-?[a-zA-Z\d])*)$",
    message="This is not a valid GitHub username.",
)


class NullableGithubUsernameField(models.CharField):  # type: ignore
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("null", True)
        kwargs.setdefault("blank", True)
        kwargs.setdefault("default", "")
        # max length of the GH username is 39 characters
        kwargs.setdefault("max_length", 39)
        super().__init__(**kwargs)

    default_validators = [
        GHUSERNAME_MAX_LENGTH_VALIDATOR,
        GHUSERNAME_REGEX_VALIDATOR,
    ]


# ORCID IDs are 16 digits split into 4 groups of 4 by hyphens; the last
# character may be "X" (ISO 7064 check digit).  The canonical form is the
# full URI.
# See https://support.orcid.org/hc/en-us/articles/360006897674,
# subsection "Storage of the ORCID iD in a database" which requires the full URI form.
ORCID_REGEX_VALIDATOR = RegexValidator(
    regex=r"^https://orcid\.org/\d{4}-\d{4}-\d{4}-\d{3}[\dX]$",
    message=(
        "Enter a valid ORCID identifier, either as a bare ID "
        "as a full URI (e.g. https://orcid.org/0000-0001-2345-6789)."
    ),
)


class OrcidField(models.CharField):  # type: ignore
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("max_length", STR_LONG)
        kwargs.setdefault(
            "help_text", "Enter your ORCID identifier as a full URI (e.g. https://orcid.org/0000-0001-2345-6789)."
        )
        super().__init__(**kwargs)

    default_validators = [ORCID_REGEX_VALIDATOR]


# Bluesky handles follow the AT Protocol handle format: a dot-separated
# domain name.
# See https://atproto.com/specs/handle
BLUESKY_HANDLE_VALIDATOR = RegexValidator(
    regex=r"^([a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$",
    message=("Enter a valid Bluesky handle (e.g. alice.bsky.social)."),
)


class BlueSkyHandleField(models.CharField):  # type: ignore
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("max_length", STR_LONG)
        kwargs.setdefault("help_text", "Enter your Bluesky handle (e.g. alice.bsky.social).")
        super().__init__(**kwargs)

    default_validators = [BLUESKY_HANDLE_VALIDATOR]


# Mastodon usernames follow the email pattern,
# see: https://docs.joinmastodon.org/user/signup/#address
# URL is mentioned to be also accepted in the documentation, but the Mastodon website mostly uses email form.
class MastodonHandleField(models.CharField):  # type: ignore
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("max_length", STR_LONG)
        kwargs.setdefault("help_text", "Enter your Mastodon handle (e.g. alice@mastodon.social).")
        super().__init__(**kwargs)

    default_validators = [EmailValidator(message="Enter a valid Mastodon handle (e.g. alice@mastodon.social).")]


# ------------------------------------------------------------


class FakeRequiredMixin:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # Intercept "fake_required" attribute that's used for marking field
        # with "*" (asterisk) even though it's not required.
        # Additionally `fake_required` doesn't trigger any validation.
        self.fake_required = kwargs.pop("fake_required", False)
        super().__init__(*args, **kwargs)


class RadioSelectWithOther(FakeRequiredMixin, forms.RadioSelect):
    """A RadioSelect widget that should render additional field ('Other').

    We have a number of occurences of two model fields bound together: one
    containing predefined set of choices, the other being a text input for
    other input user wants to choose instead of one of our predefined options.

    This widget should help with rendering two widgets in one table row."""

    other_field = None  # to be bound later

    def __init__(self, other_field_name: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.other_field_name = other_field_name


class CheckboxSelectMultipleWithOthers(FakeRequiredMixin, forms.CheckboxSelectMultiple):
    """A multiple choice widget that should render additional field ('Other').

    We have a number of occurences of two model fields bound together: one
    containing predefined set of choices, the other being a text input for
    other input user wants to choose instead of one of our predefined options.

    This widget should help with rendering two widgets in one table row."""

    other_field = None  # to be bound later

    def __init__(self, other_field_name: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.other_field_name = other_field_name


class RadioSelectFakeMultiple(FakeRequiredMixin, forms.RadioSelect):
    """Pretend to be a radio-select with multiple selection possible. This
    is intended to 'fool' Django into thinking that user selected 1 item on
    a multi-select item list."""

    allow_multiple_selected = True


class SafeLabelFromInstanceMixin:
    def label_from_instance(self, obj: Any) -> SafeString:
        return cast(SafeString, mark_safe(obj))


class SafeModelChoiceField(
    SafeLabelFromInstanceMixin,
    forms.ModelChoiceField,  # type: ignore[type-arg]
):
    pass


class SafeModelMultipleChoiceField(
    SafeLabelFromInstanceMixin,
    forms.ModelMultipleChoiceField,  # type: ignore[type-arg]
):
    pass


class CurriculumLikeObj(Protocol):
    description: str

    def __str__(self) -> str: ...


class CurriculumModelMultipleChoiceField(SafeModelMultipleChoiceField):
    def label_from_instance(self, obj: CurriculumLikeObj) -> SafeString:
        # Display in tooltip (it's a little better than popover, because it
        # auto-hides and doesn't require clicking on the element, whereas
        # popover by clicking will automatically select the clicked item)
        data = (
            '<a tabindex="0" role="button" data-bs-toggle="tooltip" '
            f'data-bs-placement="top" title="{obj.description}">{obj}</a>'
        )
        return super().label_from_instance(data)


# ------------------------------------------------------------


class TomSelectMixin:
    """Mark a select widget to be enhanced with Tom Select.

    Attributes rendered here are read by `src/static/amy_select.js`, which is loaded in `base.html`.
    """

    def build_attrs(self, base_attrs: dict[str, Any], extra_attrs: dict[str, Any] | None = None) -> dict[str, Any]:
        attrs = cast(dict[str, Any], super().build_attrs(base_attrs, extra_attrs))  # type: ignore[misc]
        attrs["class"] = f"{attrs.get('class', '')} tom-select".strip()
        if self.is_required:  # type: ignore[attr-defined]
            attrs.setdefault("data-allow-clear", "false")
        return attrs


class TomSelectWidget(FakeRequiredMixin, TomSelectMixin, forms.Select):
    """Searchable select with all options rendered on the page."""

    def optgroups(
        self, name: str, value: list[str], attrs: dict[str, Any] | None = None
    ) -> list[tuple[str | None, list[dict[str, Any]], int | None]]:
        """Ensure there's an empty option in selects that aren't required. Without it the browser would
        preselect the first option."""
        groups = super().optgroups(name, value, attrs)
        options = [option for _, group, _ in groups for option in group]
        if not self.is_required and all(str(option["value"]) != "" for option in options):
            is_selected = not any(option["selected"] for option in options)
            groups.insert(0, (None, [self.create_option(name, "", "", is_selected, 0)], 0))
        return groups


class TomSelectMultipleWidget(TomSelectMixin, forms.SelectMultiple):
    """Searchable select for multiple values, with all options rendered on the page."""


class LookupMixin:
    """Fetch options from one of the views in `src.workshops.lookups`; only selected options are rendered.

    `dependent_fields` are names of form fields, whose values are sent to the lookup view. The selection is
    cleared when any of them changes.
    """

    choices: Any
    data_view: str

    def __init__(
        self,
        attrs: dict[str, Any] | None = None,
        choices: Any = (),
        *,
        data_view: str | None = None,
        dependent_fields: Sequence[str] = (),
    ) -> None:
        super().__init__(attrs, choices)  # type: ignore[call-arg]
        if data_view is not None:
            self.data_view = data_view
        self.dependent_fields = dependent_fields

    def build_attrs(self, base_attrs: dict[str, Any], extra_attrs: dict[str, Any] | None = None) -> dict[str, Any]:
        attrs = cast(dict[str, Any], super().build_attrs(base_attrs, extra_attrs))  # type: ignore[misc]
        attrs.setdefault("data-lookup-url", reverse(self.data_view))
        if self.dependent_fields:
            attrs["data-dependent-fields"] = " ".join(self.dependent_fields)
        if not self.is_required and isinstance(self.choices, ModelChoiceIterator):  # type: ignore[attr-defined]
            attrs.setdefault("data-placeholder", self.choices.field.empty_label or "")
        return attrs

    def optgroups(
        self, name: str, value: list[str], attrs: dict[str, Any] | None = None
    ) -> list[tuple[str | None, list[dict[str, Any]], int | None]]:
        choices = self.choices
        if not isinstance(choices, ModelChoiceIterator):
            return super().optgroups(name, value, attrs)  # type: ignore[misc,no-any-return]

        # Limit choices to the selected ones, labelled the same way as in the lookup views.
        selected = {v for v in value if v not in choices.field.empty_values}
        field_name = choices.field.to_field_name or "pk"
        queryset = choices.queryset.filter(**{f"{field_name}__in": selected}) if selected else []
        try:
            self.choices = [(choices.choice(obj)[0], str(obj)) for obj in queryset]
            return super().optgroups(name, value, attrs)  # type: ignore[misc,no-any-return]
        finally:
            self.choices = choices


class TomSelectLookupWidget(LookupMixin, TomSelectWidget):
    """Select with options fetched from a lookup view."""


class TomSelectMultipleLookupWidget(LookupMixin, TomSelectMultipleWidget):
    """Select for multiple values, with options fetched from a lookup view."""


class MarkdownTextarea(forms.Textarea):
    """Textarea with a live Markdown preview rendered server-side via HTMX."""

    template_name = "markdown/widget.html"

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        context = super().get_context(name, value, attrs)
        widget_attrs = context["widget"]["attrs"]
        widget_attrs.setdefault("id", f"id_{name}")
        widget_attrs.update(
            {
                "hx-post": f"{reverse('markdown_preview')}?{urlencode({'field': name})}",
                "hx-trigger": "load, input changed delay:300ms",
                "hx-target": f"#{widget_attrs['id']}_preview",
                "hx-params": name,
                "hx-sync": "this:replace",
            }
        )
        return context


TAG_SEPARATOR = ";"


class TomSelectTagWidget(TomSelectMixin, forms.SelectMultiple):
    """Multiple free-form values, stored in a text field and separated with `TAG_SEPARATOR`."""

    def build_attrs(self, base_attrs: dict[str, Any], extra_attrs: dict[str, Any] | None = None) -> dict[str, Any]:
        # characters which end a tag
        return super().build_attrs({"data-tag-separators": ",;", **base_attrs}, extra_attrs)

    def value_from_datadict(self, data: Mapping[str, Any], files: Any, name: str) -> Any:
        # sometimes data is held as an immutable QueryDict
        # in those cases, we need to make a copy of it to "disable"
        # the mutability
        try:
            data_mutable = data.copy()  # type: ignore[attr-defined]
        except AttributeError:
            data_mutable = data

        data_mutable.setdefault(name, "")
        values = super().value_from_datadict(data_mutable, files, name)
        return TAG_SEPARATOR.join(values)

    def optgroups(
        self, name: str, value: list[str], attrs: dict[str, Any] | None = None
    ) -> list[tuple[str | None, list[dict[str, Any]], int | None]]:
        """Render only the saved tags; there are no predefined options."""
        try:
            values = value[0].split(TAG_SEPARATOR)
        except (IndexError, AttributeError):
            values = []

        selected = set(values)
        subgroup = [self.create_option(name, v, v, bool(selected), i) for i, v in enumerate(values)]
        return [(None, subgroup, 0)]


class AirportTomSelectWidget(TomSelectLookupWidget):
    """TomSelectLookupWidget pre-configured for airport IATA lookups.

    Overrides optgroups() to inject a pre-selected <option> when the field
    already has a value, so the saved airport is rendered on page load
    instead of showing an empty selection.
    """

    data_view = "airports-lookup"

    def optgroups(
        self, name: str, value: list[str], attrs: dict[str, Any] | None = None
    ) -> list[tuple[str | None, list[dict[str, Any]], int | None]]:
        if not (value and value[0]):
            return super().optgroups(name, value, attrs)

        iata_code = value[0]
        airport = IATA_AIRPORTS.get(iata_code)
        label = airport_option_label(iata_code, airport) if airport else iata_code
        option = self.create_option(name, iata_code, label, selected=True, index=0)
        return [(None, [option], 0)]


def choice_field_with_other(
    choices: Sequence[tuple[str, str]], default: str, verbose_name: str | None = None, help_text: str = ""
) -> tuple[models.CharField, models.CharField]:  # type: ignore
    assert default in [c[0] for c in choices]
    assert all(c[0] != "" for c in choices)

    field = models.CharField(  # type: ignore
        max_length=STR_MED,
        choices=choices,
        verbose_name=verbose_name,
        help_text=help_text,
        null=False,
        blank=False,
        default=default,
    )
    other_field = models.CharField(  # type: ignore
        max_length=STR_LONG,
        verbose_name=" ",
        null=False,
        blank=True,
        default="",
    )
    return field, other_field


class TimezoneChoiceField(forms.ChoiceField):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        choices = kwargs.pop("choices", zip(pytz.common_timezones, pytz.common_timezones, strict=False))
        widget = kwargs.pop("widget", TomSelectWidget)

        super().__init__(*args, **kwargs, choices=choices, widget=widget)

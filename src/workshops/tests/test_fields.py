from django import forms
from django.core.exceptions import ValidationError
from django.urls import reverse

from src.workshops.consts import COUNTRIES, IATA_AIRPORTS
from src.workshops.fields import (
    AirportTomSelectWidget,
    BlueSkyHandleField,
    MarkdownTextarea,
    MastodonHandleField,
    NullableGithubUsernameField,
    OrcidField,
    TomSelectLookupWidget,
    TomSelectMultipleLookupWidget,
    TomSelectMultipleWidget,
    TomSelectTagWidget,
    TomSelectWidget,
)
from src.workshops.models import Tag
from src.workshops.tests.base import TestBase


class TestNullableGHUsernameField(TestBase):
    def setUp(self) -> None:
        self.passing = [
            "harrypotter",
            "hp",
            "hpotter",
            "harry-potter",
            "harry-potter123",
            "Harry-Potter",
            "",
            None,
        ]

        self.failing = [
            "harry_potter",
            "harry--potter",
            "-harry",
            "potter-",
            "harry-averyveryverylongmiddlename-potter",
        ]

        self.field = NullableGithubUsernameField()

    def test_passing_usernames(self) -> None:
        """All correct usernames pass the field validation."""
        for username in self.passing:
            with self.subTest(username=username):
                self.field.run_validators(username)

    def test_failing_usernames(self) -> None:
        """All incorrect usernames don't pass the field validation."""
        for username in self.failing:
            with self.subTest(username=username), self.assertRaises(ValidationError):
                self.field.run_validators(username)


class TestOrcidField(TestBase):
    def setUp(self) -> None:
        self.passing = [
            "https://orcid.org/0000-0001-2345-6789",
            "https://orcid.org/0000-0001-2345-678X",
            "",  # blank is allowed
        ]
        self.failing = [
            "0000-0001-2345-6789",  # only URI form is accepted
            "0000-0001-2345-678X",  # only URI form is accepted
            "0000-0001-2345-678",  # last group only 3 digits, no X
            "0000-0001-2345-6789X",  # extra character
            "000-0001-2345-6789",  # first group too short
            "0000_0001_2345_6789",  # underscores instead of hyphens
            "http://orcid.org/0000-0001-2345-6789",  # http not https
            "orcid.org/0000-0001-2345-6789",  # missing scheme
            "not-an-orcid",
            "aaaa-bbbb-cccc-dddd",  # non-digit characters
        ]
        self.field = OrcidField()

    def test_passing_orcids(self) -> None:
        """Valid ORCID identifiers pass field validation."""
        for value in self.passing:
            with self.subTest(value=value):
                self.field.run_validators(value)

    def test_failing_orcids(self) -> None:
        """Invalid ORCID identifiers do not pass field validation."""
        for value in self.failing:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.field.run_validators(value)


class TestBlueSkyHandleField(TestBase):
    def setUp(self) -> None:
        self.passing = [
            "alice.bsky.social",
            "alice.com",
            "my-handle.bsky.social",
            "user123.example.org",
            "",  # blank is allowed
        ]
        self.failing = [
            "@alice.bsky.social",  # @ is not allowed
            "@alice.com",
            "alice",  # no TLD
            "@alice",  # no TLD
            ".alice.bsky.social",  # leading dot
            "alice.bsky.social.",  # trailing dot
            "alice..bsky.social",  # consecutive dots
            "-alice.bsky.social",  # label starts with hyphen
            "alice-.bsky.social",  # label ends with hyphen
        ]
        self.field = BlueSkyHandleField()

    def test_passing_handles(self) -> None:
        """Valid Bluesky handles pass field validation."""
        for value in self.passing:
            with self.subTest(value=value):
                self.field.run_validators(value)

    def test_failing_handles(self) -> None:
        """Invalid Bluesky handles do not pass field validation."""
        for value in self.failing:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.field.run_validators(value)


class TestMastodonHandleField(TestBase):
    def setUp(self) -> None:
        self.passing = [
            "alice@mastodon.social",
            "",  # blank is allowed
        ]
        self.failing = [
            "alice@",  # no domain
            "alice@mastodon",  # missing TLD
            "@mastodon.social",  # no username
            "@alice@mastodon.social",  # leading @ not allowed
            "https://mastodon.social/alice",  # URI
            "https://mastodon.social/",  # URI
            "mastodon.social/@alice",  # partial URI
            "not-a-handle",
        ]
        self.field = MastodonHandleField()

    def test_passing_handles(self) -> None:
        """Valid Mastodon handles pass field validation."""
        for value in self.passing:
            with self.subTest(value=value):
                self.field.run_validators(value)

    def test_failing_handles(self) -> None:
        """Invalid Mastodon handles do not pass field validation."""
        for value in self.failing:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.field.run_validators(value)


class TestTomSelectWidgets(TestBase):
    def test_marked_for_enhancement(self) -> None:
        """Every widget has the class which `amy_select.js` looks for."""
        # Arrange
        widgets = [
            TomSelectWidget(),
            TomSelectMultipleWidget(),
            TomSelectTagWidget(),
            TomSelectLookupWidget(data_view="person-lookup"),
            TomSelectMultipleLookupWidget(data_view="person-lookup"),
            AirportTomSelectWidget(),
        ]

        for widget in widgets:
            with self.subTest(widget=type(widget).__name__):
                # Act
                attrs = widget.build_attrs({"class": "form-select"})

                # Assert
                self.assertEqual(attrs["class"], "form-select tom-select")

    def test_empty_option_added_when_not_required(self) -> None:
        # Arrange
        widget = TomSelectWidget(choices=[("a", "A"), ("b", "B")])

        # Act
        html = widget.render("name", None)

        # Assert
        self.assertInHTML('<option value="" selected></option>', html)

    def test_empty_option_not_duplicated(self) -> None:
        # Arrange
        widget = TomSelectWidget(choices=[("", "-----"), ("a", "A")])

        # Act
        html = widget.render("name", "a")

        # Assert
        self.assertEqual(html.count('value=""'), 1)

    def test_empty_option_not_added_when_required(self) -> None:
        # Arrange
        widget = TomSelectWidget(choices=[("a", "A")])
        widget.is_required = True

        # Act
        html = widget.render("name", "a")

        # Assert
        self.assertNotIn('value=""', html)
        self.assertIn('data-allow-clear="false"', html)


class TestTomSelectLookupWidget(TestBase):
    def setUp(self) -> None:
        self.tags = [Tag.objects.create(name=f"lookup-tag-{i}", priority=i) for i in range(3)]

    def test_attributes(self) -> None:
        # Arrange
        widget = TomSelectLookupWidget(data_view="tag-lookup", dependent_fields=["account", "person"])

        # Act
        attrs = widget.build_attrs({})

        # Assert
        self.assertEqual(attrs["data-lookup-url"], reverse("tag-lookup"))
        self.assertEqual(attrs["data-dependent-fields"], "account person")

    def test_only_selected_options_rendered(self) -> None:
        # Arrange
        field = forms.ModelChoiceField(
            queryset=Tag.objects.all(), widget=TomSelectLookupWidget(data_view="tag-lookup"), required=False
        )
        tag = self.tags[1]

        # Act
        html = field.widget.render("tag", tag.pk)

        # Assert
        self.assertInHTML('<option value=""></option>', html)
        self.assertInHTML(f'<option value="{tag.pk}" selected>{tag}</option>', html)
        self.assertEqual(html.count("<option"), 2)

    def test_multiple_selected_options_rendered(self) -> None:
        # Arrange
        field = forms.ModelMultipleChoiceField(
            queryset=Tag.objects.all(), widget=TomSelectMultipleLookupWidget(data_view="tag-lookup")
        )
        selected = [tag.pk for tag in self.tags[:2]]

        # Act
        html = field.widget.render("tags", selected)

        # Assert
        self.assertEqual(html.count("<option"), 2)
        for tag in self.tags[:2]:
            self.assertInHTML(f'<option value="{tag.pk}" selected>{tag}</option>', html)


class TestTomSelectTagWidget(TestBase):
    def setUp(self) -> None:
        self.widget = TomSelectTagWidget()

    def test_optgroups(self) -> None:
        # incorrect input
        self.assertEqual(self.widget.optgroups("name", []), [(None, [], 0)])

        # correct input (1 value)
        option1 = self.widget.create_option("name", "Harry", "Harry", True, 0)
        self.assertEqual(
            self.widget.optgroups("name", ["Harry"]),
            [
                (
                    None,
                    [option1],
                    0,
                )
            ],
        )

        # correct input (2 values)
        option1 = self.widget.create_option("name", "Harry", "Harry", True, 0)
        option2 = self.widget.create_option("name", "Ron", "Ron", True, 1)
        self.assertEqual(
            self.widget.optgroups("name", ["Harry;Ron"]),
            [
                (
                    None,
                    [option1, option2],
                    0,
                )
            ],
        )


class TestAirportTomSelectWidget(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self.widget = AirportTomSelectWidget()

    def test_data_view(self) -> None:
        """Widget is pre-configured to use the airports lookup view."""
        self.assertEqual(self.widget.data_view, "airports-lookup")

    def test_optgroups_empty_string(self) -> None:
        """Empty string value delegates to parent — no airport option is injected."""
        result = self.widget.optgroups("airport_iata", [""])
        # Parent returns one group with a blank option; verify no IATA code was injected.
        self.assertEqual(len(result), 1)
        _, options, _ = result[0]
        self.assertEqual(len(options), 1)
        self.assertEqual(options[0]["value"], "")

    def test_optgroups_empty_list(self) -> None:
        """Empty value list delegates to parent — no airport option is injected."""
        result = self.widget.optgroups("airport_iata", [])
        # Parent returns one group with a blank option; verify no IATA code was injected.
        self.assertEqual(len(result), 1)
        _, options, _ = result[0]
        self.assertEqual(len(options), 1)
        self.assertEqual(options[0]["value"], "")

    def test_optgroups_known_iata_code(self) -> None:
        """A known IATA code yields a single pre-selected option with the full display label."""
        iata_code = "KRK"
        airport = IATA_AIRPORTS[iata_code]
        expected_label = f"{iata_code}: {airport['name']} ({COUNTRIES.get(airport['country'], '-')}, {airport['tz']})"
        expected_option = self.widget.create_option("airport_iata", iata_code, expected_label, True, 0)

        result = self.widget.optgroups("airport_iata", [iata_code])

        self.assertEqual(result, [(None, [expected_option], 0)])

    def test_optgroups_unknown_iata_code(self) -> None:
        """An unrecognised IATA code falls back to using the raw IATA code as the label."""
        iata_code = "ZZZ"
        expected_option = self.widget.create_option("airport_iata", iata_code, iata_code, True, 0)

        result = self.widget.optgroups("airport_iata", [iata_code])

        self.assertEqual(result, [(None, [expected_option], 0)])


class TestMarkdownTextarea(TestBase):
    def test_htmx_attributes(self) -> None:
        # Arrange
        widget = MarkdownTextarea()
        # Act
        attrs = widget.get_context("comment", "", {"id": "id_comment"})["widget"]["attrs"]
        # Assert
        self.assertEqual(attrs["hx-post"], "/markdown/preview/?field=comment")
        self.assertEqual(attrs["hx-target"], "#id_comment_preview")
        self.assertEqual(attrs["hx-params"], "comment")

    def test_renders_preview_container(self) -> None:
        # Arrange
        widget = MarkdownTextarea()
        # Act
        html = widget.render("comment", "", {"id": "id_comment"})
        # Assert
        self.assertIn('<div class="markdown-preview" id="id_comment_preview"></div>', html)

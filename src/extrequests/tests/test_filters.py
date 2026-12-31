from datetime import datetime, timedelta
from typing import Any

from django.http import QueryDict
from django.utils.datastructures import MultiValueDict

from src.dashboard.models import Continent
from src.extrequests.filters import TrainingRequestFilter, TrainingRequestListFilter, WorkshopRequestFilter
from src.offering.models import Benefit
from src.workshops.models import (
    Curriculum,
    Event,
    Language,
    Member,
    MemberRole,
    Membership,
    Organization,
    Person,
    Role,
    Tag,
    Task,
    TrainingRequest,
    WorkshopRequest,
)
from src.workshops.tests.base import TestBase


class TestTrainingRequestFilter(TestBase):
    """
    A test should exist for each filter listed in test_fields().
    """

    def setUp(self) -> None:
        super().setUp()  # create some persons
        self._setUpTags()
        self._setUpRoles()

        self.model = TrainingRequest

        self.membership = Membership.objects.create(
            name="Alpha Organization",
            registration_code="valid123",
            agreement_start=datetime.today(),
            agreement_end=datetime.today() + timedelta(weeks=52),
        )
        self.ttt_event = Event.objects.create(
            slug="training-event-ttt",
            host=self.org_alpha,
        )
        self.ttt_event.tags.add(Tag.objects.get(name="TTT"))

        # add some training requests
        # spiderman: open application, accepted and fully matched
        self.task_spiderman = Task.objects.create(
            event=self.ttt_event,
            person=self.spiderman,
            role=Role.objects.get(name="learner"),
        )
        self.request_spiderman = TrainingRequest.objects.create(
            person=self.spiderman,
            review_process="open",
            personal="Peter",
            family="Parker",
            email="peter@webslinger.net",
            state="a",
        )
        self.request_spiderman.tasks.add(self.task_spiderman)

        # ironman: preapproved application, pending, matched person
        self.request_ironman = TrainingRequest.objects.create(
            person=self.ironman,
            review_process="preapproved",
            member_code=self.membership.registration_code or "",
            event_registration_url="https://www.eventbrite.com/e/711575811407",
            personal="Tony",
            family="Stark",
            email="me@stark.com",
            affiliation="Stark Industries",
            location="New York City",
            state="p",
        )

        # blackwidow: invalid code, discarded, manually scored
        self.request_blackwidow = TrainingRequest.objects.create(
            review_process="preapproved",
            member_code="invalid",
            member_code_override=True,
            personal="Natasha",
            family="Romanova",
            email="natasha@romanova.com",
            state="d",
            score_manual=0,
        )

        # hermione: withdrawn
        self.request_hermione = TrainingRequest.objects.create(
            review_process="open",
            personal="Hermione",
            family="Granger",
            email="hermione@granger.co.uk",
            state="w",
        )

        # get filterset
        self.filterset = TrainingRequestFilter(MultiValueDict())

        # get queryset
        self.qs = TrainingRequest.objects.all()

    def test_fields(self) -> None:
        # Arrange & Act stages happen in setUp()
        # Assert
        self.assertEqual(
            set(self.filterset.filters.keys()),
            {
                "search",
                "benefit",
                "member_code",
                "state",
                "matched",
                "nonnull_manual_score",
                "invalid_member_code",
                "affiliation",
                "location",
                "eventbrite_id",
                "order_by",
            },
        )

    def test_filter_search_name(self) -> None:
        # Arrange
        filter_name = "search"
        value = "Peter Parker"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_spiderman])

    def test_filter_search_email(self) -> None:
        # Arrange
        filter_name = "search"
        value = "peter@webslinger.net"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_spiderman])

    def test_filter_member_code(self) -> None:
        # Arrange
        filter_name = "member_code"
        value = "valid123"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_state__none(self) -> None:
        # Arrange
        filter_name = "state"
        value = None

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, set(self.qs), ordered=False)

    def test_filter_state__pending(self) -> None:
        # Arrange
        filter_name = "state"
        value = "p"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_state__accepted(self) -> None:
        # Arrange
        filter_name = "state"
        value = "a"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_spiderman])

    def test_filter_state__discarded(self) -> None:
        # Arrange
        filter_name = "state"
        value = "d"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_blackwidow])

    def test_filter_state__withdrawn(self) -> None:
        # Arrange
        filter_name = "state"
        value = "w"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_hermione])

    def test_filter_state__pending_or_accepted(self) -> None:
        # Arrange
        filter_name = "state"
        value = "pa"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_spiderman, self.request_ironman], ordered=False)

    def test_filter_matched__unknown(self) -> None:
        # Arrange
        filter_name = "matched"
        value = None

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, set(self.qs), ordered=False)

    def test_filter_matched__unmatched(self) -> None:
        # Arrange
        filter_name = "matched"
        value = "u"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_blackwidow, self.request_hermione], ordered=False)

    def test_filter_matched__matched_trainee_unmatched_training(self) -> None:
        # Arrange
        filter_name = "matched"
        value = "p"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_matched__matched_trainee_and_training(self) -> None:
        # Arrange
        filter_name = "matched"
        value = "t"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_spiderman])

    def test_filter_nonnull_manual_score(self) -> None:
        # Arrange
        filter_name = "nonnull_manual_score"
        value = True

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_blackwidow])

    def test_filter_invalid_member_code__true(self) -> None:
        # Arrange
        filter_name = "invalid_member_code"
        value = True

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_blackwidow])

    def test_filter_invalid_member_code__false(self) -> None:
        # Arrange
        filter_name = "invalid_member_code"
        value = False

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, list(TrainingRequest.objects.all()))

    def test_filter_affiliation(self) -> None:
        # Arrange
        name = "affiliation"
        value = "stark"

        # Act
        result = self.filterset.filters[name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_location(self) -> None:
        # Arrange
        name = "location"
        value = "new york"

        # Act
        result = self.filterset.filters[name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_eventbrite_id__digits(self) -> None:
        # Arrange
        name = "eventbrite_id"
        value = "1407"

        # Act
        result = self.filterset.filters[name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_eventbrite_id__url(self) -> None:
        # Arrange
        name = "eventbrite_id"
        value = "https://www.eventbrite.com/myevent?eid=711575811407"

        # Act
        result = self.filterset.filters[name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.request_ironman])

    def test_filter_order_by(self) -> None:
        # Arrange
        filter_name = "order_by"
        fields = self.filterset.filters[filter_name].param_map  # type: ignore[attr-defined]
        results = {}
        # manually set some scores to order by
        # blackwidow already has score_manual=0 from setUp()
        self.request_spiderman.score_manual = 3
        self.request_spiderman.save()
        self.request_ironman.score_manual = 2
        self.request_ironman.save()
        self.request_hermione.score_manual = 1
        self.request_hermione.save()

        # default ordering is ascending
        expected_results = {
            "created_at": [
                self.request_spiderman,
                self.request_ironman,
                self.request_blackwidow,
                self.request_hermione,
            ],
            "score_total": [
                self.request_blackwidow,
                self.request_hermione,
                self.request_ironman,
                self.request_spiderman,
            ],
        }

        # Act
        for field in fields:
            results[field] = self.filterset.filters[filter_name].filter(self.qs, [field])

        # Assert
        # we don't have any unexpected fields
        self.assertEqual(fields.keys(), expected_results.keys())
        # each field was filtered correctly
        for field in fields:
            self.assertQuerySetEqual(results[field], expected_results[field], ordered=True)


class TestTrainingRequestListFilter(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self._setUpRoles()
        benefit = Benefit.objects.create(name="Carpentries Training", unit_type="seat", credits=1)
        organization = Organization.objects.create(domain="example.com", fullname="Example")
        person = Person.objects.create(
            username="zed", personal="Zed", family="Zulu", email="zed@zulu.org", affiliation="Zulu University"
        )

        self.first = TrainingRequest.objects.create(
            personal="Bob",
            family="Adams",
            email="bob@example.org",
            member_code="code-b",
            affiliation="Zoo",
            location="Berlin",
            state="p",
            score_manual=5,
            person=person,
        )
        self.second = TrainingRequest.objects.create(
            personal="Alice",
            family="Brown",
            email="alice@example.org",
            affiliation="",
            location="",
            state="a",
            score_manual=1,
            benefit=benefit,
        )
        self.third = TrainingRequest.objects.create(
            personal="Carol",
            family="Clark",
            email="carol@example.org",
            member_code="code-a",
            affiliation="Aquarium",
            location="Athens",
            state="p",
            score_manual=3,
        )
        # two trainings: the request must not be listed twice
        for slug in ("2030-01-01-ttt-online", "2030-02-02-ttt-online"):
            event = Event.objects.create(slug=slug, host=organization)
            self.first.tasks.add(Task.objects.create(event=event, person=person, role=Role.objects.get(name="learner")))

    def filter(self, query: str) -> list[TrainingRequest]:
        return list(TrainingRequestListFilter(QueryDict(query), TrainingRequest.objects.all()).qs)

    def test_order_by(self) -> None:
        # Arrange
        first, second, third = self.first, self.second, self.third
        expected = {
            "firstname": [second, first, third],
            "-firstname": [third, first, second],
            "lastname": [first, second, third],
            "score_total": [second, third, first],
            "created_at": [first, second, third],
            "-created_at": [third, second, first],
            "state": [second, first, third],
            # rows without a value go last regardless of the direction
            "member_code": [third, first, second],
            "-member_code": [first, third, second],
            "affiliation": [third, first, second],
            "-affiliation": [first, third, second],
            "location": [third, first, second],
            "-location": [first, third, second],
            "benefit": [second, first, third],
            "-benefit": [second, first, third],
            "trainee": [first, second, third],
            "-trainee": [first, second, third],
            "training": [first, second, third],
            "-training": [first, second, third],
        }

        for order_by, requests in expected.items():
            with self.subTest(order_by=order_by):
                # Act
                result = self.filter(f"state=&matched=&order_by={order_by}")

                # Assert
                self.assertEqual(result, requests)

    def test_order_by_with_distinct_filters(self) -> None:
        """These filters use `distinct()`, which limits what the database can sort by."""
        # Arrange
        columns = TrainingRequestListFilter.base_filters["order_by"].param_map  # type: ignore[attr-defined]

        for column in columns:
            with self.subTest(column=column):
                # Act
                result = self.filter(f"state=&matched=t&affiliation=zoo&order_by=-{column}")

                # Assert
                self.assertEqual(result, [self.first])

    def test_search(self) -> None:
        # Arrange
        expected = {
            "alice": [self.second],
            "example.org": [self.first, self.second, self.third],
            "zulu": [self.first],
            "carpentries": [self.second],
            "CODE-A": [self.third],
            "aquarium": [self.third],
            "berlin": [self.first],
            "ttt-online": [self.first],
            "bob+zulu+2030-02": [self.first],
            "bob+aquarium": [],
        }

        for query, requests in expected.items():
            with self.subTest(query=query):
                # Act
                result = self.filter(f"state=&matched=&q={query}")

                # Assert
                self.assertEqual(result, requests)

    def test_default_filters(self) -> None:
        """Default filters are used until any of the sidebar filters is set."""
        # Arrange
        unmatched = [self.second, self.third]
        everything = [self.first, self.second, self.third]
        expected = {
            "": unmatched,
            "page=1": unmatched,
            "items_per_page=50&order_by=created_at": unmatched,
            "q=example.org": unmatched,
            "state=&matched=": everything,
            "location=": everything,
        }

        for query, requests in expected.items():
            with self.subTest(query=query):
                # Act
                result = self.filter(query)

                # Assert
                self.assertEqual(result, requests)


class TestWorkshopRequestFilter(TestBase):
    """
    A test should exist for each filter listed in test_fields().
    """

    def setUp(self) -> None:
        super().setUp()  # create some persons
        self._setUpTags()
        self._setUpRoles()

        self.model = WorkshopRequest

        self.membership = Membership.objects.create(
            name="Alpha Organization",
            registration_code="valid123",
            agreement_start=datetime.today(),
            agreement_end=datetime.today() + timedelta(weeks=52),
        )
        Member.objects.create(
            membership=self.membership,
            organization=self.org_alpha,
            role=MemberRole.objects.all()[0],
        )

        kwargs: dict[str, Any] = dict(
            state="p",
            personal="Harry",
            family="Potter",
            email="harry@hogwarts.edu",
            institution_other_name="Hogwarts",
            location="Scotland",
            country="GB",
            preferred_dates=None,
            other_preferred_dates="soon",
            language=Language.objects.get(name="English"),
            audience_description="Students of Hogwarts",
            administrative_fee="nonprofit",
            scholarship_circumstances="",
            travel_expences_management="booked",
            travel_expences_management_other="",
            institution_restrictions="no_restrictions",
            institution_restrictions_other="",
            carpentries_info_source_other="",
            user_notes="",
        )

        # add some workshop requests
        # together these cover all test cases
        # 1. Request for a workshop in GB,
        # pending
        self.req_pending_country_gb = WorkshopRequest.objects.create(**kwargs)
        # 2. Request for a workshop in US,
        # from a member institution but without the member code,
        # assigned to an admin,
        # discarded
        kwargs["institution_other_name"] = ""
        kwargs["institution"] = self.org_alpha
        kwargs["assigned_to"] = self.spiderman
        kwargs["country"] = "US"
        kwargs["state"] = "d"
        self.req_assigned_discarded_unused_code = WorkshopRequest.objects.create(**kwargs)
        # 3. Request for a workshop in US,
        # from a member institution but without the member code,
        # with a preferred date selected which falls during the membership,
        # pending
        kwargs.pop("assigned_to")
        kwargs["preferred_dates"] = datetime.today() + timedelta(weeks=5)
        kwargs["state"] = "p"
        self.req_pending_dates_unused_code = WorkshopRequest.objects.create(**kwargs)
        # 4. Request for a workshop in the US,
        # from a member institution with their code,
        # with a preferred curriculum selected,
        # accepted
        kwargs["member_code"] = "valid123"
        kwargs["state"] = "a"
        self.req_accepted_valid_code_curriculum_chosen = WorkshopRequest.objects.create(**kwargs)
        self.req_accepted_valid_code_curriculum_chosen.requested_workshop_types.set(
            Curriculum.objects.filter(slug="dc-ecology-r")
        )

        # get filterset
        self.filterset = WorkshopRequestFilter({})

        # get queryset
        self.qs = WorkshopRequest.objects.all()

    def test_fields(self) -> None:
        # Arrange & Act stages happen in setUp()
        # Assert
        self.assertEqual(
            set(self.filterset.filters.keys()),
            {
                "state",
                "assigned_to",
                "country",
                "continent",
                "requested_workshop_types",
                "unused_member_code",
                "order_by",
            },
        )

    def test_filter_state__any(self) -> None:
        # Arrange
        filter_name = "state"
        value = ""

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, set(self.qs), ordered=False)

    def test_filter_state__pending(self) -> None:
        # Arrange
        filter_name = "state"
        value = "p"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_pending_country_gb, self.req_pending_dates_unused_code])

    def test_filter_state__accepted(self) -> None:
        # Arrange
        filter_name = "state"
        value = "a"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_accepted_valid_code_curriculum_chosen])

    def test_filter_state_discarded(self) -> None:
        # Arrange
        filter_name = "state"
        value = "d"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_assigned_discarded_unused_code])

    def test_filter_assigned_to(self) -> None:
        # Arrange
        filter_name = "assigned_to"
        value = self.spiderman

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_assigned_discarded_unused_code])

    def test_filter_country(self) -> None:
        # Arrange
        filter_name = "country"
        value = "GB"

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_pending_country_gb])

    def test_filter_continent(self) -> None:
        # Arrange
        filter_name = "continent"
        value = Continent.objects.get(name="Europe").pk

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_pending_country_gb])

    def test_filter_requested_workshop_types(self) -> None:
        # Arrange
        filter_name = "requested_workshop_types"
        value = Curriculum.objects.filter(slug="dc-ecology-r")

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(result, [self.req_accepted_valid_code_curriculum_chosen])

    def test_filter_unused_member_code(self) -> None:
        # Arrange
        filter_name = "unused_member_code"
        value = True

        # Act
        result = self.filterset.filters[filter_name].filter(self.qs, value)

        # Assert
        self.assertQuerySetEqual(
            result,
            [
                self.req_assigned_discarded_unused_code,
                self.req_pending_dates_unused_code,
            ],
        )

    def test_filter_order_by(self) -> None:
        # Arrange
        filter_name = "order_by"
        fields = self.filterset.filters[filter_name].param_map  # type: ignore[attr-defined]
        results = {}

        # default ordering is ascending
        expected_results = {
            "created_at": [
                self.req_pending_country_gb,
                self.req_assigned_discarded_unused_code,
                self.req_pending_dates_unused_code,
                self.req_accepted_valid_code_curriculum_chosen,
            ],
        }

        # Act
        for field in fields:
            results[field] = self.filterset.filters[filter_name].filter(self.qs, [field])

        # Assert
        # we don't have any unexpected fields
        self.assertEqual(fields.keys(), expected_results.keys())
        # each field was filtered correctly
        for field in fields:
            self.assertQuerySetEqual(results[field], expected_results[field], ordered=True)

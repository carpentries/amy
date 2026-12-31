from datetime import date

from django.contrib.contenttypes.models import ContentType
from django.core.handlers.wsgi import WSGIRequest
from django.db.models import Q
from django.http.response import Http404
from django.test import RequestFactory, override_settings
from django.urls import reverse

from src.communityroles.models import CommunityRoleConfig
from src.fiscal.models import Consortium
from src.offering.models import Account, AccountBenefit, Benefit
from src.workshops.lookups import (
    AccountBenefitSeatsLookupView,
    AwardLookupView,
    BenefitSeatsLookupView,
    EventLookupForAwardsView,
    EventLookupView,
    GenericObjectLookupView,
    KnowledgeDomainLookupView,
    MembershipLookupForTasksView,
    MembershipLookupView,
    OfferingAccountRelation,
    TTTEventLookupView,
    urlpatterns,
)
from src.workshops.models import (
    Award,
    Badge,
    Event,
    KnowledgeDomain,
    Lesson,
    Membership,
    Organization,
    Person,
    Role,
    Tag,
    TrainingProgress,
    TrainingRequest,
    TrainingRequirement,
)
from src.workshops.tests.base import (
    TestBase,
    TestViewPermissionsMixin,
    consent_to_all_required_consents,
)


class TestLookups(TestBase):
    """Test suite for lookup views."""

    def setUp(self) -> None:
        # prepare urlpatterns; only include lookup views that are restricted
        # to logged-in users and/or admins
        self.patterns_nonrestricted = ("language-lookup", "airports-lookup")
        self.urlpatterns = filter(lambda pattern: pattern.name not in self.patterns_nonrestricted, urlpatterns)

    def test_login_regression(self) -> None:
        """Make sure lookups are login-protected"""
        for pattern in self.urlpatterns:
            rv = self.client.get(reverse(pattern.name))
            self.assertEqual(rv.status_code, 403, pattern.name)  # forbidden

        self._setUpUsersAndLogin()
        for pattern in self.urlpatterns:
            rv = self.client.get(reverse(pattern.name))
            self.assertEqual(rv.status_code, 200, pattern.name)  # OK

    def test_response_for_admin(self) -> None:
        """Lookups work on their own, without any prior rendering of the form."""
        # Arrange
        self._setUpUsersAndLogin()
        self._setUpTags()
        # these views require an additional parameter with the content type
        requires_params = ("generic-object-lookup", "offering-account-relation-lookup")
        names = [str(pattern.name) for pattern in urlpatterns if pattern.name not in requires_params]

        for name in names:
            with self.subTest(name=name):
                # Act
                rv = self.client.get(reverse(name), {"term": "a"})

                # Assert
                self.assertEqual(rv.status_code, 200)
                self.assertIsInstance(rv.json()["results"], list)

    def test_search_and_pagination(self) -> None:
        # Arrange
        self._setUpUsersAndLogin()
        Tag.objects.bulk_create([Tag(name=f"paginated-{i:02}", priority=0) for i in range(30)])
        url = reverse("tag-lookup")

        # Act
        first = self.client.get(url, {"term": "paginated"}).json()
        second = self.client.get(url, {"term": "paginated", "page": "2"}).json()

        # Assert
        self.assertEqual((len(first["results"]), first["more"]), (25, True))
        self.assertEqual((len(second["results"]), second["more"]), (5, False))
        self.assertEqual(set(first["results"][0]), {"id", "text"})


class TestKnowledgeDomainLookupView(TestBase):
    def setUpView(self, term: str = "") -> KnowledgeDomainLookupView:
        # path doesn't matter
        request = RequestFactory().get("/")
        view = KnowledgeDomainLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_term(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(KnowledgeDomain.objects.all()), ordered=False)

    def test_get_queryset_simple_term(self) -> None:
        # Arrange
        term = "ed"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            list(KnowledgeDomain.objects.filter(name__icontains=term)),
            ordered=False,
        )


class TestCommunityRoleLookupView(TestBase):
    def test_results_include_config_details(self) -> None:
        """`communityrole_form.js` needs the configuration to toggle fields in the form."""
        # Arrange
        self._setUpUsersAndLogin()
        badge = Badge.objects.create(name="lookup-badge", title="Lookup badge")
        content_type = ContentType.objects.get_for_model(Person)
        config = CommunityRoleConfig.objects.create(
            name="lookup-config",
            display_name="Lookup config",
            link_to_award=True,
            award_badge_limit=badge,
            link_to_membership=False,
            link_to_partnership=True,
            additional_url=True,
            generic_relation_content_type=content_type,
        )

        # Act
        rv = self.client.get(reverse("community-role-lookup"), {"term": "lookup-config"})

        # Assert
        self.assertEqual(
            rv.json()["results"],
            [
                {
                    "id": config.pk,
                    "text": "Lookup config",
                    "link_to_award": True,
                    "award_badge_limit": badge.pk,
                    "link_to_membership": False,
                    "link_to_partnership": True,
                    "additional_url": True,
                    "generic_relation_content_type": content_type.pk,
                }
            ],
        )


class TestAwardLookupView(TestBase):
    def setUpView(self, term: str = "", badge: int | None = None) -> AwardLookupView:
        # path doesn't matter
        request = RequestFactory().get("/" if badge is None else f"/?badge={badge}")
        view = AwardLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_term(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertEqual(set(queryset), set(Award.objects.all()))

    def test_get_queryset_simple_term(self) -> None:
        # Arrange
        term = "term"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertEqual(
            set(queryset),
            set(
                Award.objects.filter(
                    Q(person__personal__icontains=term)
                    | Q(person__middle__icontains=term)
                    | Q(person__family__icontains=term)
                    | Q(person__email__icontains=term)
                    | Q(badge__name__icontains=term)
                )
            ),
        )

    def test_get_queryset_badge(self) -> None:
        # Arrange
        badge = self.swc_instructor.pk
        view = self.setUpView(badge=badge)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertEqual(set(queryset), set(Award.objects.filter(badge__pk=badge)))

    def test_get_queryset_badge_and_term(self) -> None:
        # Arrange
        badge = self.swc_instructor.pk
        term = "term"
        view = self.setUpView(term=term, badge=badge)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertEqual(
            set(queryset),
            set(
                Award.objects.filter(badge__pk=badge).filter(
                    Q(person__personal__icontains=term)
                    | Q(person__middle__icontains=term)
                    | Q(person__family__icontains=term)
                    | Q(person__email__icontains=term)
                    | Q(badge__name__icontains=term)
                )
            ),
        )


class TestEventLookupView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self._setUpRoles()
        self._setUpTags()

        self.event = Event.objects.create(slug="queryset-test", host=self.org_alpha)
        self.event_2 = Event.objects.create(slug="different-slug-test", host=self.org_alpha)
        self.ttt_event = Event.objects.create(slug="queryset-test-ttt", host=self.org_alpha)
        self.ttt_event.tags.add(Tag.objects.get(name="TTT"))

    def setUpView(self, term: str = "", person: int | None = None) -> EventLookupView:
        # path doesn't matter
        request = RequestFactory().get("/" if person is None else f"/?person={person}")
        view = EventLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_term(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(list(Event.objects.all())))

    def test_get_queryset_term(self) -> None:
        # Arrange
        term = "query"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.event, self.ttt_event], ordered=False)


class TestEventLookupForAwardsView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self._setUpRoles()
        self._setUpTags()

        self.event = Event.objects.create(slug="queryset-test", host=self.org_alpha)
        self.ttt_event = Event.objects.create(slug="queryset-test-ttt", host=self.org_alpha)
        self.ttt_event.tags.add(Tag.objects.get(name="TTT"))
        self.ttt_event.task_set.create(person=self.blackwidow, role=Role.objects.get(name="learner"))
        TrainingProgress.objects.create(
            trainee=self.blackwidow,
            requirement=TrainingRequirement.objects.get(name="Training"),
            state="p",
            event=self.ttt_event,
        )
        self.ttt_event_2 = Event.objects.create(slug="different-slug-ttt", host=self.org_alpha)
        self.ttt_event_2.tags.add(Tag.objects.get(name="TTT"))
        self.ttt_event_2.task_set.create(person=self.blackwidow, role=Role.objects.get(name="learner"))
        TrainingProgress.objects.create(
            trainee=self.blackwidow,
            requirement=TrainingRequirement.objects.get(name="Training"),
            state="p",
            event=self.ttt_event_2,
        )

    def setUpView(
        self, term: str = "", person: int | None = None, badge: int | None = None
    ) -> EventLookupForAwardsView:
        # path doesn't matter
        request = RequestFactory().get(f"/?person={person if person else ''}&badge={badge if badge else ''}")
        view = EventLookupForAwardsView(request=request, term=term)
        return view

    def test_get_queryset_no_args(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Event.objects.all()))

    def test_get_queryset_term(self) -> None:
        # Arrange
        term = "query"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.event, self.ttt_event], ordered=False)

    def test_get_queryset_person(self) -> None:
        """Person alone should not change results."""
        # Arrange
        view = self.setUpView(person=self.blackwidow.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            list(Event.objects.all()),
        )

    def test_get_queryset_badge(self) -> None:
        """Badge alone should not change results."""
        # Arrange
        view = self.setUpView(badge=self.instructor_badge.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            list(Event.objects.all()),
        )

    def test_get_queryset_person_and_instructor_badge(self) -> None:
        """Person and instructor badge combined should change results."""
        # Arrange
        view = self.setUpView(person=self.blackwidow.pk, badge=self.instructor_badge.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.ttt_event, self.ttt_event_2], ordered=False)

    def test_get_queryset_person_and_non_instructor_badge(self) -> None:
        """Person and maintainer badge combined should not change results."""
        # Arrange
        view = self.setUpView(person=self.blackwidow.pk, badge=Badge.objects.get(name="maintainer").pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            list(Event.objects.all()),
        )

    def test_get_queryset_person_and_badge_and_term(self) -> None:
        # Arrange
        term = "query"
        view = self.setUpView(term=term, person=self.blackwidow.pk, badge=self.instructor_badge.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            [self.ttt_event],
        )


class TestTTTEventLookupView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self._setUpRoles()
        self._setUpTags()

        self.event = Event.objects.create(slug="queryset-test", host=self.org_alpha)
        self.event.tags.add(Tag.objects.get(name="TTT"))
        self.event.task_set.create(person=self.blackwidow, role=Role.objects.get(name="learner"))
        self.event2 = Event.objects.create(slug="different-slug", host=self.org_alpha)
        self.event2.tags.add(Tag.objects.get(name="TTT"))
        self.event2.task_set.create(person=self.blackwidow, role=Role.objects.get(name="learner"))

    def setUpView(self, term: str = "", trainee: int | None = None) -> TTTEventLookupView:
        # path doesn't matter
        request = RequestFactory().get("/" if trainee is None else f"/?trainee={trainee}")
        view = TTTEventLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_term_no_trainee(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Event.objects.ttt()))

    def test_get_queryset_term(self) -> None:
        # Arrange
        term = "query"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.event])

    def test_get_queryset_trainee(self) -> None:
        # Arrange
        view = self.setUpView(trainee=self.blackwidow.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.event, self.event2], ordered=False)

    def test_get_queryset_trainee_and_term(self) -> None:
        # Arrange
        term = "query"
        view = self.setUpView(term=term, trainee=self.blackwidow.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(
            queryset,
            [self.event],
        )


class TestMembershipLookupView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self._setUpRoles()
        self._setUpTags()

        self.membership_alpha = Membership.objects.create(
            name="Alpha Organization",
            variant="bronze",
            agreement_start=date(2023, 8, 15),
            agreement_end=date(2024, 8, 14),
            contribution_type="financial",
            registration_code="alpha44",
        )
        self.membership_beta = Membership.objects.create(
            name="Beta Organization Unique",
            variant="bronze",
            agreement_start=date(2023, 9, 15),
            agreement_end=date(2024, 9, 14),
            contribution_type="financial",
            registration_code="beta55",
        )
        self.membership_gamma = Membership.objects.create(
            name="Gamma Organization",
            variant="silver",
            agreement_start=date(2023, 10, 15),
            agreement_end=date(2023, 11, 14),
            contribution_type="financial",
            registration_code="gamma66",
        )

    def setUpView(self, term: str = "") -> MembershipLookupView:
        # path doesn't matter
        request = RequestFactory().get("/")
        view = MembershipLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_term(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_term__date(self) -> None:
        # Arrange
        term = "2023-08-30"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_alpha], ordered=False)

    def test_get_queryset_term__organization_name(self) -> None:
        # Arrange
        term = "alpha"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_alpha], ordered=False)

    def test_get_queryset_term__membership_name(self) -> None:
        # Arrange
        term = "unique"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_beta], ordered=False)

    def test_get_queryset_term__variant(self) -> None:
        # Arrange
        term = "bronze"
        view = self.setUpView(term=term)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_alpha, self.membership_beta], ordered=False)


class TestMembershipLookupForTasksView(TestMembershipLookupView):
    def setUp(self) -> None:
        super().setUp()

        self.role = Role.objects.get(name="learner")

        self.event = Event.objects.create(slug="test-event", host=self.org_alpha)
        self.ttt_event = Event.objects.create(slug="test-ttt", host=self.org_alpha)
        self.ttt_event.tags.add(Tag.objects.get(name="TTT"))

        # create some training requests
        TrainingRequest.objects.create(
            person=self.blackwidow, member_code=self.membership_alpha.registration_code or ""
        )
        TrainingRequest.objects.create(person=self.blackwidow, member_code=self.membership_beta.registration_code or "")

    def setUpView(
        self,
        term: str = "",
        person: int | None = None,
        role: int | None = None,
        event: int | None = None,
    ) -> MembershipLookupForTasksView:
        # path doesn't matter
        request = RequestFactory().get(
            f"/?person={person if person else ''}&role={role if role else ''}&event={event if event else ''}"
        )
        view = MembershipLookupForTasksView(request=request, term=term)
        return view

    def test_get_queryset_no_args(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_person(self) -> None:
        """Person alone should not change results."""
        # Arrange
        view = self.setUpView(person=self.blackwidow.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_role(self) -> None:
        """Role alone should not change results."""
        # Arrange
        view = self.setUpView(role=self.role.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_event(self) -> None:
        """Event alone should not change results."""
        # Arrange
        view = self.setUpView(event=self.ttt_event.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_person_and_non_learner_role_and_ttt_event(self) -> None:
        """Any query with a non-learner role should not change results."""
        # Arrange
        view = self.setUpView(
            person=self.blackwidow.pk,
            role=Role.objects.get(name="instructor").pk,
            event=self.ttt_event.pk,
        )
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_person_and_learner_role_and_non_ttt_event(self) -> None:
        """Any query with a non-TTT event should not change results."""
        # Arrange
        view = self.setUpView(
            person=self.blackwidow.pk,
            role=self.role.pk,
            event=self.event.pk,
        )
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, list(Membership.objects.all()), ordered=False)

    def test_get_queryset_person_and_learner_role_and_ttt_event(self) -> None:
        """Person, role, and event combined should change results."""
        # Arrange
        view = self.setUpView(person=self.blackwidow.pk, role=self.role.pk, event=self.ttt_event.pk)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_alpha, self.membership_beta], ordered=False)

    def test_get_queryset_person_and_learner_role_and_ttt_event_and_term(self) -> None:
        """Person, role, event, and term combined should change results."""
        # Arrange
        term = "alpha"
        view = self.setUpView(
            term=term,
            person=self.blackwidow.pk,
            role=self.role.pk,
            event=self.ttt_event.pk,
        )
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertQuerySetEqual(queryset, [self.membership_alpha], ordered=False)


class TestGenericObjectLookupView(TestBase):
    def setUpRequest(self, path: str) -> WSGIRequest:
        return RequestFactory().get(path)

    def setUpView(self, content_type: ContentType | None = None) -> GenericObjectLookupView:
        # path doesn't matter
        path = "/"
        if content_type:
            path = f"/?content_type={content_type.pk}"
        request = self.setUpRequest(path)
        view = GenericObjectLookupView(request=request, content_type=content_type)
        return view

    def test_get_queryset_no_content_type_returns_empty_results(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertTrue(queryset.model is None)
        # QuerySets created without model param don't support comparisons to
        # EmptyQuerySet or checking if underlying `query` is empty. So the easiest way
        # I figured was to check if `.model` is None.

    def test_get_queryset_invalid_content_type_raises_404(self) -> None:
        # Arrange
        view = self.setUpView(content_type=ContentType(pk=1000000, app_label="Test", model="Test"))
        # Act & Assert
        with self.assertRaises(Http404):
            view.get_queryset()

    def test_get_queryset_concrete_content_type_returns_queryset_for_that_model(self) -> None:
        # Arrange
        content_type = ContentType.objects.get_for_model(Lesson)
        view = self.setUpView(content_type=content_type)
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertEqual(queryset.model, Lesson)
        self.assertEqual(set(queryset), set(Lesson.objects.all()))

    def test_get_response(self) -> None:
        # Arrange
        content_type = ContentType.objects.get_for_model(Badge)
        view = self.setUpView(content_type=content_type)
        request = self.setUpRequest("/")

        # Act
        result = view.get(request)  # type: ignore[arg-type]
        # Assert
        self.assertEqual(
            result.content.decode("utf-8"),
            '{"results": ['
            '{"text": "Software Carpentry Instructor", "id": 1}, '
            '{"text": "Data Carpentry Instructor", "id": 2}, '
            '{"text": "Maintainer", "id": 3}, '
            '{"text": "Trainer", "id": 4}, '
            '{"text": "Mentor", "id": 5}, '
            '{"text": "Mentee", "id": 6}, '
            '{"text": "Library Carpentry Instructor", "id": 7}, '
            '{"text": "Instructor", "id": '
            f"{self.instructor_badge.pk}"
            "}]}",
        )

    def test_permissions_no_content_type(self) -> None:
        # Arrange
        content_type = ""
        view = self.setUpView()
        # Act
        result = view.test_func(content_type)  # type: ignore
        # Assert
        self.assertFalse(result)

    def test_permissions_content_type_doesnt_exist(self) -> None:
        # Arrange
        content_type = "-1"
        view = self.setUpView()
        # Act
        result = view.test_func(content_type)  # type: ignore
        # Assert
        self.assertFalse(result)


class TestGenericObjectLookupViewInvalidContentType(TestBase):
    def test_access_denied(self) -> None:
        """Missing or malformed content type shouldn't crash the view."""
        # Arrange
        self._setUpUsersAndLogin()
        url = reverse("generic-object-lookup")

        for params in ({}, {"content_type": ""}, {"content_type": "abc"}, {"content_type": "0"}):
            with self.subTest(params=params):
                # Act
                rv = self.client.get(url, params)

                # Assert
                self.assertEqual(rv.status_code, 403)


class TestGenericObjectLookupViewUserPermissions(TestViewPermissionsMixin, TestBase):
    """Integration tests for user passing test on specific Model instances.

    If user has "view_model" permissions, they should be let in."""

    def setUp(self) -> None:
        super().setUp()
        self.user = Person.objects.create_user(
            "testuser",
            "Personal",
            "Family",
            "personal.family@example.org",
            "secretpassword",
        )
        self.model = Badge
        self.permissions = ["view_badge"]
        self.methods = ["GET"]
        self.content_type = ContentType.objects.get_for_model(self.model)
        self.view_url = reverse("generic-object-lookup") + f"?content_type={self.content_type.pk}"
        # prevent redirect to accept terms from middleware
        consent_to_all_required_consents(self.user)


@override_settings(FLAGS={"SERVICE_OFFERING": [("boolean", True)]})
class TestOfferingAccountRelation(TestViewPermissionsMixin, TestBase):
    def setUp(self) -> None:
        super().setUp()
        self.user = Person.objects.create_user(
            "testuser",
            "Personal",
            "Family",
            "personal.family@example.org",
            "secretpassword",
        )
        self.model = Person
        self.permissions = ["view_person"]
        self.methods = ["GET"]
        self.content_type = ContentType.objects.get_for_model(self.model)
        self.view_url = reverse("offering-account-relation-lookup") + "?content_type_name=individual"
        # prevent redirect to accept terms from middleware
        consent_to_all_required_consents(self.user)

    def test_get_test_func__no_parameter(self) -> None:
        # Arrange
        view = OfferingAccountRelation()
        request = RequestFactory().get("/")
        view.setup(request)

        # Act
        partial_function = view.get_test_func()

        # Assert
        self.assertEqual(
            partial_function.keywords["content_type"],  # type: ignore[attr-defined]
            0,
        )

    def test_get_test_func(self) -> None:
        # Arrange
        view = OfferingAccountRelation()
        request = RequestFactory().get("/?content_type_name=consortium")
        view.setup(request)

        # Act
        partial_function = view.get_test_func()

        # Assert
        self.assertEqual(
            partial_function.keywords["content_type"],  # type: ignore[attr-defined]
            ContentType.objects.get_for_model(Consortium).pk,
        )


class TestAccountBenefitsLookupView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        partner = Organization.objects.create(fullname="Test Partner", domain="testpartner.org")
        account = Account.objects.create(
            account_type=Account.AccountTypeChoices.ORGANISATION,
            generic_relation=partner,
        )
        self.benefit_it = Benefit.objects.create(
            name="Instructor Training",
            description="Instructor Training benefit",
            unit_type="seat",
            credits=10,
        )
        self.benefit_other = Benefit.objects.create(
            name="Other Benefit",
            description="Other benefit",
            unit_type="seat",
            credits=5,
        )
        self.ab_it = AccountBenefit.objects.create(
            account=account,
            benefit=self.benefit_it,
            registration_code="test-code1",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            allocation=10,
        )
        self.ab_other = AccountBenefit.objects.create(
            account=account,
            benefit=self.benefit_other,
            registration_code="test-code2",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            allocation=5,
        )

    def setUpView(self, term: str = "", benefit: str = "") -> AccountBenefitSeatsLookupView:
        """There are 2 AccountBenefit views: one for seat-type and one for event-type.
        This test will use the seat-type view."""
        url = f"/?benefit={benefit}" if benefit else "/"
        request = RequestFactory().get(url)
        view = AccountBenefitSeatsLookupView(request=request, term=term)
        return view

    def test_get_queryset_no_filter(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertIn(self.ab_it, queryset)
        self.assertIn(self.ab_other, queryset)

    def test_get_queryset_benefit_ttt(self) -> None:
        # Arrange
        view = self.setUpView(benefit="TTT")
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertIn(self.ab_it, queryset)
        self.assertNotIn(self.ab_other, queryset)

    def test_get_queryset_benefit_unknown_value(self) -> None:
        # Arrange
        view = self.setUpView(benefit="UNKNOWN")
        # Act
        queryset = view.get_queryset()
        # Assert - unknown value is not in the whitelist, so no extra filtering
        self.assertIn(self.ab_it, queryset)
        self.assertIn(self.ab_other, queryset)

    def test_parse_results(self) -> None:
        # Arrange
        view = self.setUpView()
        queryset = view.get_queryset().order_by("registration_code")
        # Act
        results = view.parse_results(list(queryset))
        # Assert
        expected_results = [
            {
                "id": str(self.ab_it.pk),
                "text": str(self.ab_it),
                "benefit_id": str(self.benefit_it.pk),
                "benefit_name": self.benefit_it.name,
            },
            {
                "id": str(self.ab_other.pk),
                "text": str(self.ab_other),
                "benefit_id": str(self.benefit_other.pk),
                "benefit_name": self.benefit_other.name,
            },
        ]
        self.assertEqual(results, expected_results)


class TestBenefitsLookupView(TestBase):
    def setUp(self) -> None:
        super().setUp()
        self.benefit_it, _ = Benefit.objects.get_or_create(
            name="Instructor Training",
            defaults=dict(
                description="Instructor Training benefit",
                unit_type="seat",
                credits=10,
            ),
        )
        self.benefit_other = Benefit.objects.create(
            name="Other Benefit",
            description="Other benefit",
            unit_type="seat",
            credits=5,
        )

    def setUpView(self, term: str = "") -> BenefitSeatsLookupView:
        """There are 2 Benefit views: one for seat-type and one for event-type.
        This test will use the seat-type view."""
        request = RequestFactory().get("/")
        view = BenefitSeatsLookupView(request=request, term=term)
        return view

    def test_get_queryset(self) -> None:
        # Arrange
        view = self.setUpView()
        # Act
        queryset = view.get_queryset()
        # Assert
        self.assertIn(self.benefit_it, queryset)
        self.assertIn(self.benefit_other, queryset)

    def test_parse_results(self) -> None:
        # Arrange
        view = self.setUpView()
        queryset = view.get_queryset().order_by("name")
        # Act
        results = view.parse_results(list(queryset))
        # Assert
        expected_results = [
            {
                "id": str(self.benefit_it.pk),
                "text": str(self.benefit_it),
                "benefit_id": str(self.benefit_it.pk),
                "benefit_name": self.benefit_it.name,
            },
            {
                "id": str(self.benefit_other.pk),
                "text": str(self.benefit_other),
                "benefit_id": str(self.benefit_other.pk),
                "benefit_name": self.benefit_other.name,
            },
        ]
        self.assertEqual(results, expected_results)

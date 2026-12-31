import logging
import operator
import re
from collections.abc import Callable, Sequence
from datetime import datetime
from functools import partial, reduce
from typing import Any, TypedDict

from airportsdata import Airport
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Model, Q
from django.db.models.query import QuerySet
from django.http import HttpRequest, HttpResponseBase, JsonResponse
from django.http.response import Http404
from django.urls import path
from django.views.generic.list import BaseListView

from src.communityroles.models import CommunityRoleConfig
from src.fiscal.models import Consortium, MembershipPersonRole, Partnership, PartnershipTier
from src.offering.models import Account, AccountBenefit, Benefit
from src.workshops import models
from src.workshops.base_views import AuthenticatedHttpRequest
from src.workshops.consts import ACCOUNT_BENEFIT_FILTER_WHITELIST, COUNTRIES, IATA_AIRPORTS, airport_option_label
from src.workshops.utils.access import LoginNotRequiredMixin, OnlyForAdminsNoRedirectMixin

logger = logging.getLogger("amy")


class LookupEntry(TypedDict):
    text: str
    id: int


class LookupView(BaseListView[Any]):
    """Base for views returning options for `TomSelectLookupWidget`, optionally narrowed down by a search term.

    These views are plain endpoints, so every one of them must control access on its own.
    """

    paginate_by = 25
    term: str

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        self.term = request.GET.get("term", "")
        self.object_list = self.get_queryset()
        context = self.get_context_data()
        return JsonResponse(
            {
                "results": self.parse_results(context["object_list"]),
                "more": context["page_obj"].has_next(),
            }
        )

    def parse_results(self, object_list: Sequence[Any]) -> Sequence[Any]:
        return [LookupEntry(text=str(obj), id=obj.pk) for obj in object_list]


class TagLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_tag"]

    def get_queryset(self) -> QuerySet[models.Tag]:
        q = models.Tag.objects.all()
        if self.term:
            return q.filter(name__icontains=self.term)
        return q


class BadgeLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_badge"]

    def get_queryset(self) -> QuerySet[models.Badge]:
        q = models.Badge.objects.all()
        if self.term:
            return q.filter(Q(name__icontains=self.term) | Q(title__icontains=self.term))
        return q


class LessonLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_lesson"]

    def get_queryset(self) -> QuerySet[models.Lesson]:
        q = models.Lesson.objects.all()
        if self.term:
            return q.filter(name__icontains=self.term)
        return q


class EventLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_event"]

    def get_queryset(self) -> QuerySet[models.Event]:
        results = models.Event.objects.all()

        if self.term:
            results = results.filter(slug__icontains=self.term)

        return results


class EventLookupForAwardsView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_event"]

    def get_queryset(self) -> QuerySet[models.Event]:
        results = models.Event.objects.all()

        # if awarding an Instructor badge, find relevant events this person attended
        person = self.request.GET.get("person")
        badge = self.request.GET.get("badge")
        if person and badge and int(badge) == models.Badge.objects.get(name="instructor").pk:
            learner_progresses = models.TrainingProgress.objects.filter(
                trainee__id=person,
                requirement__in=models.TrainingRequirement.objects.filter(event_required=True),
                state="p",
            )
            results = results.filter(trainingprogress__in=learner_progresses)

        if self.term:
            results = results.filter(slug__icontains=self.term)

        return results


class TTTEventLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_event"]

    def get_queryset(self) -> QuerySet[models.Event]:
        results = models.Event.objects.ttt()

        # trainee is provided through the TrainingProgress creation views
        # for which learner tasks are relevant
        if trainee := self.request.GET.get("trainee"):
            learner_tasks = models.Task.objects.filter(role__name="learner", person__id=trainee)
            results = results.filter(task__in=learner_tasks)

        if self.term:
            results = results.filter(slug__icontains=self.term)

        return results


class TrainingSkillupEventLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_event"]

    def get_queryset(self) -> QuerySet[models.Event]:
        results = models.Event.objects.filter(event_category__name__in=["training", "skillup"])

        if self.term:
            results = results.filter(slug__icontains=self.term)

        return results


class OrganizationEntry(TypedDict):
    fullname: str
    text: str
    id: int


class OrganizationLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_organization"]

    def get_queryset(self) -> QuerySet[models.Organization]:
        results = models.Organization.objects.order_by("fullname")

        if self.term:
            results = results.filter(Q(domain__icontains=self.term) | Q(fullname__icontains=self.term))

        return results

    def parse_results(self, object_list: Sequence[models.Organization]) -> list[OrganizationEntry]:
        return [
            {
                "fullname": obj.fullname,
                "text": str(obj),
                "id": obj.pk,
            }
            for obj in object_list
        ]


class AdministratorOrganizationLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_organization"]

    def get_queryset(self) -> QuerySet[models.Organization]:
        results = models.Organization.objects.administrators()

        if self.term:
            results = results.filter(Q(domain__icontains=self.term) | Q(fullname__icontains=self.term))

        return results


class MembershipLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_membership"]

    def get_queryset(self) -> QuerySet[models.Membership]:
        results = models.Membership.objects.order_by("-agreement_start", "name")

        if self.term:
            # parse query into date
            try:
                date = datetime.strptime(self.term, "%Y-%m-%d").date()
            except ValueError:
                date = None

            # filter by membership name
            name = Q(name__icontains=self.term)

            # filter by organization name
            org_q = Q(organizations__domain__icontains=self.term) | Q(organizations__fullname__icontains=self.term)

            # filter by variant
            variant_q = Q(variant__icontains=self.term)

            if date:
                # filter by agreement date range
                agreement_q = Q(agreement_start__lte=date, agreement_end__gte=date)

                results = results.filter(name | org_q | variant_q | agreement_q).distinct()
            else:
                results = results.filter(name | org_q | variant_q).distinct()

        return results


class MembershipLookupForTasksView(MembershipLookupView):
    def get_queryset(self) -> QuerySet[models.Membership]:
        results = super().get_queryset()

        # if this is a TTT learner task,
        # find the membership from the associated training request
        person = self.request.GET.get("person")
        role = self.request.GET.get("role")
        event = self.request.GET.get("event")
        ttt_tag = models.Tag.objects.get(name="TTT")
        if (
            person
            and role
            and event
            and models.Role.objects.get(id=role).name == "learner"
            and ttt_tag in models.Event.objects.get(id=event).tags.all()
        ):
            training_requests = models.TrainingRequest.objects.filter(person__id=person)
            member_codes = training_requests.values_list("member_code")
            results = results.filter(registration_code__in=member_codes)

        return results


class MemberRoleLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_memberrole"]

    def get_queryset(self) -> QuerySet[models.MemberRole]:
        q = models.MemberRole.objects.all()
        if self.term:
            return q.filter(Q(name__icontains=self.term) | Q(verbose_name__icontains=self.term))
        return q


class MembershipPersonRoleLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["fiscal.view_membershippersonrole"]

    def get_queryset(self) -> QuerySet[MembershipPersonRole]:
        q = MembershipPersonRole.objects.all()
        if self.term:
            return q.filter(Q(name__icontains=self.term) | Q(verbose_name__icontains=self.term))
        return q


class PersonLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_person"]

    def get_queryset(self) -> QuerySet[models.Person]:
        results = models.Person.objects.all()

        if self.term:
            filters = [
                Q(personal__icontains=self.term),
                Q(family__icontains=self.term),
                Q(email__icontains=self.term),
                Q(secondary_email__icontains=self.term),
                Q(username__icontains=self.term),
            ]

            # split query into first and last names
            tokens = re.split(r"\s+", self.term)
            if len(tokens) == 2:
                name1, name2 = tokens
                complex_q = (Q(personal__icontains=name1) & Q(family__icontains=name2)) | (
                    Q(personal__icontains=name2) & Q(family__icontains=name1)
                )
                filters.append(complex_q)

            # this is brilliant: it applies OR to all search filters
            results = results.filter(reduce(operator.or_, filters))

        return results


class CommunityRoleLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    """Lookup view for community roles."""

    permission_required = ["communityroles.view_communityroleconfig"]

    def get_queryset(self) -> QuerySet[CommunityRoleConfig]:
        results = CommunityRoleConfig.objects.all()

        if self.term:
            results = results.filter(Q(name__icontains=self.term) | Q(display_name__icontains=self.term))
        return results

    def parse_results(self, object_list: Sequence[CommunityRoleConfig]) -> list[dict[str, Any]]:
        # Apart from `id` and `text`, these values are used in `communityrole_form.js` to toggle form fields.
        return [
            {
                "id": obj.pk,
                "text": str(obj),
                "link_to_award": obj.link_to_award,
                "award_badge_limit": obj.award_badge_limit_id,
                "link_to_membership": obj.link_to_membership,
                "link_to_partnership": obj.link_to_partnership,
                "additional_url": obj.additional_url,
                "generic_relation_content_type": obj.generic_relation_content_type_id,
            }
            for obj in object_list
        ]


class InstructorLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    """Lookup view for instructors using Community Roles approach (Instructor Role)."""

    permission_required = ["workshops.view_person"]

    def get_queryset(self) -> QuerySet[models.Person]:
        results = models.Person.objects.filter(communityrole__config__name="instructor").distinct()

        if self.term:
            filters = [
                Q(personal__icontains=self.term),
                Q(family__icontains=self.term),
                Q(email__icontains=self.term),
                Q(secondary_email__icontains=self.term),
                Q(username__icontains=self.term),
            ]

            # split query into first and last names
            tokens = re.split(r"\s+", self.term)
            if len(tokens) == 2:
                name1, name2 = tokens
                complex_q = (Q(personal__icontains=name1) & Q(family__icontains=name2)) | (
                    Q(personal__icontains=name2) & Q(family__icontains=name1)
                )
                filters.append(complex_q)

            results = results.filter(reduce(operator.or_, filters))

        return results


class AdminLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    """The same as PersonLookup, but allows only to select administrators.

    Administrator is anyone with superuser power or in "administrators" group.
    """

    permission_required = ["workshops.view_person"]

    def get_queryset(self) -> QuerySet[models.Person]:
        admin_group = Group.objects.get(name="administrators")
        results = models.Person.objects.filter(Q(is_superuser=True) | Q(groups__in=[admin_group]))

        if self.term:
            results = results.filter(
                Q(personal__icontains=self.term)
                | Q(family__icontains=self.term)
                | Q(email__icontains=self.term)
                | Q(secondary_email__icontains=self.term)
                | Q(username__icontains=self.term)
            )

        return results


class LanguageLookupView(LoginNotRequiredMixin, LookupView):
    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        self.subtag = "subtag" in request.GET
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[models.Language]:
        results = models.Language.objects.all()

        if self.term:
            results = results.filter(Q(name__icontains=self.term) | Q(subtag__icontains=self.term))

            if self.subtag:
                return results.filter(subtag__iexact=self.term)

        results = results.annotate(person_count=Count("person")).order_by("-person_count")

        return results


class KnowledgeDomainLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_knowledgedomain"]

    def get_queryset(self) -> QuerySet[models.KnowledgeDomain]:
        results = models.KnowledgeDomain.objects.all()

        if self.term:
            results = results.filter(Q(name__icontains=self.term))

        results = results.annotate(person_count=Count("person")).order_by("-person_count")

        return results


class TrainingRequestLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    """The same as PersonLookup, but allows only to select administrators.

    Administrator is anyone with superuser power or in "administrators" group.
    """

    permission_required = ["workshops.view_trainingrequest"]

    def get_queryset(self) -> QuerySet[models.TrainingRequest]:
        results = models.TrainingRequest.objects.all()

        if self.term:
            # search for name if two words provided
            tok = re.split(r"\s+", self.term)
            if len(tok) == 2:
                name_q = Q(personal__icontains=tok[0], family__icontains=tok[1]) | Q(
                    personal__icontains=tok[1], family__icontains=tok[0]
                )
            else:
                # empty Q
                name_q = Q(id=0)

            results = results.filter(
                Q(personal__icontains=self.term)
                | Q(family__icontains=self.term)
                | Q(email__icontains=self.term)
                | Q(secondary_email__icontains=self.term)
                | name_q
            )

        return results


class AwardLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["workshops.view_award"]

    def get_queryset(self) -> QuerySet[models.Award]:
        results = models.Award.objects.all()

        if badge := self.request.GET.get("badge"):
            results = results.filter(badge__pk=badge)

        if person := self.request.GET.get("person"):
            results = results.filter(person__pk=person)

        if self.term:
            results = results.filter(
                Q(person__personal__icontains=self.term)
                | Q(person__middle__icontains=self.term)
                | Q(person__family__icontains=self.term)
                | Q(person__email__icontains=self.term)
                | Q(badge__name__icontains=self.term)
            )

        return results


class GenericObjectLookupView(
    LoginRequiredMixin,
    UserPassesTestMixin,
    LookupView,
):
    content_type: ContentType | None
    request: AuthenticatedHttpRequest
    raise_exception = True  # prevent redirect to login page on unauthenticated user

    def get_test_func(self) -> Callable[[], bool]:
        try:
            content_type = int(self.request.GET.get("content_type", ""))
        except ValueError:
            content_type = 0  # doesn't exist, so access is denied
        return partial(self.test_func, content_type=content_type)

    def test_func(self, content_type: int) -> bool:  # type: ignore
        # Get the ContentType.
        try:
            self.content_type = ContentType.objects.get(pk=int(content_type))
        except (ContentType.DoesNotExist, ValueError):
            self.content_type = None
            logger.error(f"GenericObjectLookup tried to look up non-existing ContentType pk={content_type}")
            return False

        # Find "view" permission name for model of type ContentType.
        action = "view"
        codename = f"{action}_{self.content_type.model}"
        # Build permission name. The same way is used in for example ModelAdmin.
        permission_name = f"{self.content_type.app_label}.{codename}"

        # Check is user has view permissions for that ContentType.
        return self.request.user.has_perm(permission_name)

    def get_queryset(self) -> QuerySet[Model]:
        if not self.content_type:
            return QuerySet()

        try:
            return self.content_type.model_class()._default_manager.all()  # type: ignore
        except AttributeError as e:
            logger.error(f"ContentType {self.content_type} may be stale (model class doesn't exist). Error: {e}")
            raise Http404("ContentType not found.") from e

    def get(
        self,
        request: AuthenticatedHttpRequest,  # type: ignore[override]
        *args: Any,
        **kwargs: Any,
    ) -> JsonResponse:
        self.object_list = self.get_queryset()
        return JsonResponse(
            {
                "results": [
                    {
                        "text": str(obj),
                        "id": obj.pk,
                    }
                    for obj in self.object_list
                ],
            }
        )


class OfferingAccountRelation(GenericObjectLookupView):
    content_type: ContentType | None
    content_type_name: str
    term: str
    request: AuthenticatedHttpRequest
    raise_exception = True  # prevent redirect to login page on unauthenticated user

    def get_test_func(self) -> Callable[[], bool]:
        self.content_type_name = self.request.GET.get("content_type_name", "")
        mapped = Account.ACCOUNT_TYPE_MAPPING.get(self.content_type_name)
        if not mapped:
            return partial(self.test_func, content_type=0)

        self.content_type = ContentType.objects.get(app_label=mapped[0], model=mapped[1])
        return partial(self.test_func, content_type=self.content_type.pk)

    def get_queryset(
        self,
    ) -> QuerySet[models.Person] | QuerySet[models.Organization] | QuerySet[Consortium] | QuerySet[Partnership]:
        qs = super().get_queryset()

        term = self.request.GET.get("term", "")
        if not term:
            return qs  # type: ignore

        if self.content_type_name == "individual":
            qs = qs.filter(Q(personal__icontains=term) | Q(family__icontains=term) | Q(email__icontains=term))

        if self.content_type_name == "organisation":
            qs = qs.filter(Q(domain__icontains=term) | Q(fullname__icontains=term))

        if self.content_type_name == "consortium":
            qs = qs.filter(Q(name__icontains=term) | Q(description__icontains=term))

        return qs  # type: ignore


class AirportsLookupView(LoginNotRequiredMixin, LookupView):
    def filter_results(self, results: list[tuple[str, Airport]], term: str) -> list[tuple[str, Airport]]:
        lowered_term = term.lower()
        return [
            (key, value)
            for key, value in results
            if lowered_term in key.lower()
            or lowered_term in value["name"].lower()
            or lowered_term in COUNTRIES.get(value["country"], "-").lower()
        ]

    def get_queryset(self) -> list[tuple[str, Airport]]:  # type: ignore[override]
        results = sorted(IATA_AIRPORTS.items(), key=lambda k: k[0])

        if self.term:
            results = self.filter_results(results, self.term)

        return results

    def get(
        self,
        request: AuthenticatedHttpRequest,  # type: ignore[override]
        *args: Any,
        **kwargs: Any,
    ) -> JsonResponse:
        self.term = request.GET.get("term", "")
        self.object_list = self.get_queryset()
        return JsonResponse(
            {
                "results": [
                    {
                        "text": airport_option_label(iata_code=key, airport=value),
                        "id": key,
                    }
                    for key, value in self.object_list
                ],
            }
        )


class PartnershipLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["fiscal.view_partnership"]

    def get_queryset(self) -> QuerySet[Partnership]:
        results = Partnership.objects.order_by("name", "agreement_start")

        account_id = self.request.GET.get("account")

        if self.term:
            results = results.filter(name__icontains=self.term)
        if account_id:
            results = results.filter(account_id=account_id)

        return results

    def parse_results(self, object_list: Sequence[Partnership]) -> list[Any]:
        return [
            {
                "text": str(obj),
                "agreement_start": obj.agreement_start,
                "agreement_end": obj.agreement_end,
                "id": obj.pk,
            }
            for obj in object_list
        ]


class PartnershipTierLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["fiscal.view_partnershiptier"]

    def get_queryset(self) -> QuerySet[PartnershipTier]:
        q = PartnershipTier.objects.order_by("credits", "name")
        if self.term:
            q = q.filter(name__icontains=self.term)
        return q

    def parse_results(self, object_list: Sequence[PartnershipTier]) -> list[Any]:
        return [
            {
                "id": str(obj.pk),
                "text": str(obj),
                "credits": obj.credits,
                "is_custom": obj.is_custom,
            }
            for obj in object_list
        ]


class AccountBenefitsLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["offering.view_accountbenefit"]
    unit_type: str

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = ""

    def get_queryset(self) -> QuerySet[AccountBenefit]:
        results = AccountBenefit.objects.select_related("benefit", "partnership").order_by(
            "partnership__name", "benefit__name"
        )

        if self.unit_type in ("seat", "event"):
            results = results.filter(benefit__unit_type=self.unit_type)

        benefit_filter = self.request.GET.get("benefit", "")
        if benefit_filter in ACCOUNT_BENEFIT_FILTER_WHITELIST:
            results = results.filter(benefit__name=ACCOUNT_BENEFIT_FILTER_WHITELIST[benefit_filter])

        if self.term:
            results = results.filter(
                Q(partnership__name__icontains=self.term)
                | Q(benefit__name__icontains=self.term)
                | Q(benefit__description__icontains=self.term)
            )

        return results

    def parse_results(self, object_list: Sequence[AccountBenefit]) -> list[Any]:
        return [
            {
                "id": str(obj.pk),
                "text": str(obj),
                "benefit_id": str(obj.benefit_id),
                "benefit_name": obj.benefit.name,
            }
            for obj in object_list
        ]


class AccountBenefitSeatsLookupView(AccountBenefitsLookupView):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = "seat"


class AccountBenefitEventsLookupView(AccountBenefitsLookupView):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = "event"


class BenefitsLookupView(OnlyForAdminsNoRedirectMixin, PermissionRequiredMixin, LookupView):
    permission_required = ["offering.view_benefit"]
    unit_type: str

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = ""

    def get_queryset(self) -> QuerySet[Benefit]:
        results = Benefit.objects.all()

        if self.unit_type in ("seat", "event"):
            results = results.filter(unit_type=self.unit_type)

        if self.term:
            results = results.filter(Q(name__icontains=self.term) | Q(description__icontains=self.term))

        return results

    def parse_results(self, object_list: Sequence[Benefit]) -> list[Any]:
        # `benefit_id` / `benefit_name` are named the same as in `AccountBenefitsLookupView`,
        # so that the client can read the underlying benefit from either lookup.
        return [
            {
                "id": str(obj.pk),
                "text": str(obj),
                "benefit_id": str(obj.pk),
                "benefit_name": obj.name,
            }
            for obj in object_list
        ]


class BenefitSeatsLookupView(BenefitsLookupView):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = "seat"


class BenefitEventsLookupView(BenefitsLookupView):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.unit_type = "event"


urlpatterns = [
    path("tags/", TagLookupView.as_view(), name="tag-lookup"),
    path("badges/", BadgeLookupView.as_view(), name="badge-lookup"),
    path("lessons/", LessonLookupView.as_view(), name="lesson-lookup"),
    path("events/", EventLookupView.as_view(), name="event-lookup"),
    path(
        "events_for_awards/",
        EventLookupForAwardsView.as_view(),
        name="event-lookup-for-awards",
    ),
    path("ttt_events/", TTTEventLookupView.as_view(), name="ttt-event-lookup"),
    path("events/trainings-skillups/", TrainingSkillupEventLookupView.as_view(), name="training-skillup-event-lookup"),
    path("organizations/", OrganizationLookupView.as_view(), name="organization-lookup"),
    path(
        "admin_orgs/",
        AdministratorOrganizationLookupView.as_view(),
        name="administrator-org-lookup",
    ),
    path("memberships/", MembershipLookupView.as_view(), name="membership-lookup"),
    path(
        "memberships_for_tasks/",
        MembershipLookupForTasksView.as_view(),
        name="membership-lookup-for-tasks",
    ),
    path("member-roles/", MemberRoleLookupView.as_view(), name="memberrole-lookup"),
    path(
        "membership-person-roles/",
        MembershipPersonRoleLookupView.as_view(),
        name="membershippersonrole-lookup",
    ),
    path("persons/", PersonLookupView.as_view(), name="person-lookup"),
    path("admins/", AdminLookupView.as_view(), name="admin-lookup"),
    # uses community role
    path("communityroles/", CommunityRoleLookupView.as_view(), name="community-role-lookup"),
    path("instructors/", InstructorLookupView.as_view(), name="instructor-lookup"),
    path("languages/", LanguageLookupView.as_view(), name="language-lookup"),
    path(
        "knowledge_domains/",
        KnowledgeDomainLookupView.as_view(),
        name="knowledge-domains-lookup",
    ),
    path(
        "training_requests/",
        TrainingRequestLookupView.as_view(),
        name="trainingrequest-lookup",
    ),
    path("awards/", AwardLookupView.as_view(), name="award-lookup"),
    path("generic/", GenericObjectLookupView.as_view(), name="generic-object-lookup"),
    path("offering-account-relation/", OfferingAccountRelation.as_view(), name="offering-account-relation-lookup"),
    path("airports/", AirportsLookupView.as_view(), name="airports-lookup"),
    path("partnerships/", PartnershipLookupView.as_view(), name="partnership-lookup"),
    path("partnership-tiers/", PartnershipTierLookupView.as_view(), name="partnership-tier-lookup"),
    path("account-benefits-seats/", AccountBenefitSeatsLookupView.as_view(), name="account-benefit-seats-lookup"),
    path("account-benefits-events/", AccountBenefitEventsLookupView.as_view(), name="account-benefit-events-lookup"),
    path("benefits-seats/", BenefitSeatsLookupView.as_view(), name="benefit-seats-lookup"),
    path("benefits-events/", BenefitEventsLookupView.as_view(), name="benefit-events-lookup"),
]

import base64
import json
from datetime import date
from typing import Any
from unittest.mock import patch

import requests_mock
from django.db.models import QuerySet
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from reversion.models import Version

from src.pretix.importer import ORGANIZATION_DOMAIN, create_event
from src.pretix.utils import PretixEventRef
from src.workshops.models import Event, Organization

BASE_URL = "https://pretix.example.org"
SERIES_URL = f"{BASE_URL}/api/v1/organizers/community-events/events/welcome-sessions/"
SUBEVENT_URL = f"{SERIES_URL}subevents/845/"
EVENT_REF = PretixEventRef("community-events", "welcome-sessions", 845)
SERIES = {"slug": "welcome-sessions", "has_subevents": True, "timezone": "America/New_York"}

pretix_settings = override_settings(
    PRETIX_URL=BASE_URL,
    PRETIX_ORGANIZERS={"community-events": "secret", "training": "training-secret"},
    PRETIX_PROXY="",
    PRETIX_IMPORT_ORGANIZER="community-events",
    PRETIX_IMPORT_SERIES=["welcome-sessions"],
    PRETIX_WEBHOOK_USERNAME="pretix",
    PRETIX_WEBHOOK_PASSWORD="hook-password",
)


def make_subevent(**kwargs: Any) -> dict[str, Any]:
    return {
        "id": 845,
        "name": {"en": "Welcome Session"},
        "active": True,
        "is_public": True,
        "date_from": "2027-02-02T01:00:00Z",  # still February 1st in New York
        "date_to": "2027-02-02T02:00:00Z",
        "location": {"en": "Main Hall\nNew York"},
        "geo_lat": "40.7",
        "geo_lon": "-74.0",
        **kwargs,
    }


class PretixImportTestCase(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        # Created in a migration, but it may be missing if the test database was flushed and kept (`--keepdb`).
        Organization.objects.get_or_create(
            domain=ORGANIZATION_DOMAIN, defaults={"fullname": "Carpentries Community Events"}
        )


@pretix_settings
class TestPretixWebhook(PretixImportTestCase):
    def setUp(self) -> None:
        self.client = Client(enforce_csrf_checks=True)
        self.url = reverse("pretix_webhook")
        self.payload: dict[str, Any] = {
            "notification_id": 1,
            "organizer": "community-events",
            "event": "welcome-sessions",
            "subevent": 845,
            "action": "pretix.subevent.added",
        }

    def post(self, body: Any = None, password: str = "hook-password") -> HttpResponse:
        credentials = base64.b64encode(f"pretix:{password}".encode()).decode()
        return self.client.post(  # type: ignore[return-value]
            self.url,
            data=body if isinstance(body, str) else json.dumps(self.payload if body is None else body),
            content_type="application/json",
            headers={"Authorization": f"Basic {credentials}"},
        )

    def test_event_created(self) -> None:
        # Arrange
        with requests_mock.Mocker() as mock:
            mock.get(SERIES_URL, json=SERIES)
            mock.get(SUBEVENT_URL, json=make_subevent())

            # Act
            response = self.post()

        # Assert
        self.assertEqual(response.status_code, 201)
        event = Event.objects.get(pretix_subevent_id=845)
        self.assertEqual(event.slug, "2027-02-01-welcome-sessions-845")
        self.assertEqual((event.start, event.end), (date(2027, 2, 1), date(2027, 2, 1)))
        self.assertEqual(event.host.fullname, "Carpentries Community Events")
        self.assertEqual(event.sponsor, event.host)
        self.assertEqual(event.administrator, event.host)
        self.assertIn(event.host, Organization.objects.administrators())
        self.assertEqual(event.venue, "Main Hall New York")
        self.assertEqual((event.latitude, event.longitude), (40.7, -74.0))
        self.assertEqual(event.public_status, "public")
        self.assertEqual(event.pretix_url, f"{BASE_URL}/community-events/welcome-sessions/845/")
        self.assertEqual(Version.objects.get_for_object(event).count(), 1)

    def test_draft_created_as_private(self) -> None:
        # Arrange
        subevent = make_subevent(active=False, date_to=None, location=None, geo_lat=None, geo_lon=None)
        with requests_mock.Mocker() as mock:
            mock.get(SERIES_URL, json=SERIES)
            mock.get(SUBEVENT_URL, json=subevent)

            # Act
            response = self.post()

        # Assert
        self.assertEqual(response.status_code, 201)
        event = Event.objects.get(pretix_subevent_id=845)
        self.assertEqual(event.public_status, "private")
        self.assertEqual(event.end, event.start)
        self.assertEqual(event.venue, "")

    def test_duplicate_delivery(self) -> None:
        # Arrange
        create_event(EVENT_REF, SERIES, make_subevent())

        # Act
        with requests_mock.Mocker() as mock:
            response = self.post()

        # Assert
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mock.call_count, 0)
        self.assertEqual(Event.objects.count(), 1)

    def test_manually_linked_event_not_duplicated(self) -> None:
        # Arrange
        host = Organization.objects.create(domain="example.org", fullname="Example")
        Event.objects.create(
            slug="manual", host=host, pretix_url=f"{BASE_URL}/community-events/welcome-sessions/845?voucher=X"
        )

        # Act
        with requests_mock.Mocker():
            response = self.post()

        # Assert
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Event.objects.count(), 1)

    def test_similar_pretix_url_is_not_a_duplicate(self) -> None:
        # Arrange
        host = Organization.objects.create(domain="example.org", fullname="Example")
        Event.objects.create(slug="manual", host=host, pretix_url=f"{BASE_URL}/community-events/welcome-sessions/8451/")
        with requests_mock.Mocker() as mock:
            mock.get(SERIES_URL, json=SERIES)
            mock.get(SUBEVENT_URL, json=make_subevent())

            # Act
            response = self.post()

        # Assert
        self.assertEqual(response.status_code, 201)

    def test_invalid_credentials(self) -> None:
        # Act
        response = self.post(password="wrong")

        # Assert
        self.assertEqual(response.status_code, 401)

    def test_missing_credentials(self) -> None:
        # Act
        response = self.client.post(self.url, data="{}", content_type="application/json")

        # Assert
        self.assertEqual(response.status_code, 401)

    def test_malformed_credentials(self) -> None:
        # Arrange
        valid = base64.b64encode(b"pretix:hook-password").decode()
        for header in ["Basic", "Basic not-base64!", "Basic \u00e9", f"Bearer {valid}", valid]:
            with self.subTest(header=header):
                # Act
                response = self.client.post(
                    self.url, data="{}", content_type="application/json", headers={"Authorization": header}
                )

                # Assert
                self.assertEqual(response.status_code, 401)

    @override_settings(PRETIX_WEBHOOK_PASSWORD="")
    def test_empty_password_rejects_all_calls(self) -> None:
        # Act
        response = self.post(password="")

        # Assert
        self.assertEqual(response.status_code, 401)

    def test_get_not_allowed(self) -> None:
        # Act
        response = self.client.get(self.url)

        # Assert
        self.assertEqual(response.status_code, 405)

    def test_irrelevant_calls_accepted_without_import(self) -> None:
        # Arrange
        overrides: list[dict[str, Any]] = [
            {"action": "pretix.subevent.changed"},
            {"event": "other-series"},
            {"organizer": "training"},
            {"event": ["welcome-sessions"]},
        ]
        for override in overrides:
            with self.subTest(override=override), requests_mock.Mocker() as mock:
                # Act
                response = self.post(self.payload | override)

                # Assert
                self.assertEqual(response.status_code, 200)
                self.assertEqual(mock.call_count, 0)
        self.assertFalse(Event.objects.exists())

    def test_invalid_payload(self) -> None:
        # Arrange
        bodies = ["not json", "[]", json.dumps(self.payload | {"subevent": "../1"})]
        for body in bodies:
            with self.subTest(body=body):
                # Act
                response = self.post(body)

                # Assert
                self.assertEqual(response.status_code, 400)

    def test_pretix_failure_is_retried(self) -> None:
        # Arrange
        responses: list[dict[str, Any]] = [
            {"status_code": 500},
            {"status_code": 404},
            {"json": make_subevent(date_from=None)},
        ]
        for kwargs in responses:
            with self.subTest(kwargs=kwargs), requests_mock.Mocker() as mock:
                mock.get(SERIES_URL, json=SERIES)
                mock.get(SUBEVENT_URL, **kwargs)

                # Act
                response = self.post()

                # Assert
                self.assertEqual(response.status_code, 503)
        self.assertFalse(Event.objects.exists())


@pretix_settings
class TestCreateEvent(PretixImportTestCase):
    def test_date_imported_only_once(self) -> None:
        # Arrange
        existing, _ = create_event(EVENT_REF, SERIES, make_subevent())

        # Act
        event, created = create_event(EVENT_REF, SERIES, make_subevent(date_from="2027-03-02T12:00:00Z"))

        # Assert
        self.assertEqual(event, existing)
        self.assertFalse(created)
        self.assertEqual(event.start, date(2027, 2, 1))
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Version.objects.get_for_object(event).count(), 1)

    def test_concurrent_import(self) -> None:
        # Arrange
        existing, _ = create_event(EVENT_REF, SERIES, make_subevent())
        real_get = QuerySet.get

        # The other import is saved only after this one has checked that the event doesn't exist.
        def get_after_race(queryset: QuerySet[Any], *args: Any, **kwargs: Any) -> Any:
            if queryset.model is Event and not missed:
                missed.append(True)
                raise Event.DoesNotExist
            return real_get(queryset, *args, **kwargs)

        missed: list[bool] = []

        # Act
        with patch.object(QuerySet, "get", get_after_race):
            event, created = create_event(EVENT_REF, SERIES, make_subevent())

        # Assert
        self.assertEqual(missed, [True])
        self.assertEqual(event, existing)
        self.assertFalse(created)
        self.assertEqual(Event.objects.count(), 1)

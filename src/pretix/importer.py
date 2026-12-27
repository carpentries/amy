"""Recreate dates of Pretix event series ("sub-events") as AMY events.

Events are only ever created. Later changes in Pretix are not synchronised, so that they don't
overwrite edits made in AMY.
"""

import logging
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.text import slugify
from reversion import revisions as reversion

from src.pretix.utils import (
    PretixClient,
    PretixError,
    PretixEventRef,
    PretixURLError,
    parse_pretix_event_url,
)
from src.workshops.models import Event, Organization

logger = logging.getLogger("amy")

# Used as host, sponsor and administrator of the imported events. Created in a migration.
ORGANIZATION_DOMAIN = "carpentries.org/community-events/"

# Pretix gives up on a webhook call after 30 seconds, and the import makes two requests.
IMPORT_TIMEOUT_SECONDS = 10


def is_series_imported(organizer: str, series: str) -> bool:
    return organizer == settings.PRETIX_IMPORT_ORGANIZER and series in settings.PRETIX_IMPORT_SERIES


def find_imported_event(event_ref: PretixEventRef) -> Event | None:
    """Find an event imported earlier, or one that was manually linked to the same Pretix date."""
    if event := Event.objects.filter(pretix_subevent_id=event_ref.subevent_id).first():
        return event

    path = f"/{event_ref.organizer}/{event_ref.event}/{event_ref.subevent_id}"
    for event in Event.objects.filter(pretix_url__contains=path):
        try:
            if parse_pretix_event_url(event.pretix_url) == event_ref:
                return event
        except PretixURLError:
            continue
    return None


def _localized_text(value: str | dict[str, str] | None) -> str:
    """Pretix returns multi-lingual strings as {language: text}. English is preferred."""
    if isinstance(value, dict):
        value = value.get("en") or next((text for text in value.values() if text), "")
    return " ".join((value or "").split())


def _local_date(value: str, timezone: ZoneInfo) -> date:
    return datetime.fromisoformat(value).astimezone(timezone).date()


def event_fields(event_ref: PretixEventRef, series: dict[str, Any], subevent: dict[str, Any]) -> dict[str, Any]:
    """Turn Pretix data into values of AMY event fields, without organizations."""
    try:
        # Dates are in UTC, so they need to be converted before the time is dropped.
        timezone = ZoneInfo(series["timezone"])
        start = _local_date(subevent["date_from"], timezone)
        end = _local_date(subevent["date_to"], timezone) if subevent.get("date_to") else start
        latitude = float(subevent["geo_lat"]) if subevent.get("geo_lat") is not None else None
        longitude = float(subevent["geo_lon"]) if subevent.get("geo_lon") is not None else None
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise PretixError(f"Pretix returned unexpected data for date {event_ref.subevent_id}: {exc!r}") from exc

    # Pretix allows dots in slugs, AMY doesn't.
    series_slug = slugify(event_ref.event.replace(".", "-"))
    venue_max_length = Event._meta.get_field("venue").max_length
    is_public = bool(subevent.get("active")) and bool(subevent.get("is_public", True))

    return dict(
        slug=f"{start:%Y-%m-%d}-{series_slug}-{event_ref.subevent_id}",
        start=start,
        end=end,
        venue=_localized_text(subevent.get("location"))[:venue_max_length],
        latitude=latitude,
        longitude=longitude,
        public_status="public" if is_public else "private",
        pretix_url=(
            f"{settings.PRETIX_URL.rstrip('/')}/{event_ref.organizer}/{event_ref.event}/{event_ref.subevent_id}/"
        ),
    )


def create_event(event_ref: PretixEventRef, series: dict[str, Any], subevent: dict[str, Any]) -> tuple[Event, bool]:
    """Save a Pretix date as an AMY event, unless it was already imported. Returns (event, created).

    Concurrent imports of the same date are resolved by the unique constraint on `pretix_subevent_id`.
    Events linked manually by `pretix_url` aren't detected here, use `find_imported_event` first."""
    organization = Organization.objects.get(domain=ORGANIZATION_DOMAIN)
    defaults = event_fields(event_ref, series, subevent) | {
        "host": organization,
        "sponsor": organization,
        "administrator": organization,
    }
    with reversion.create_revision():  # type: ignore[no-untyped-call]
        event, created = Event.objects.get_or_create(pretix_subevent_id=event_ref.subevent_id, defaults=defaults)
        reversion.set_comment("Imported from Pretix.")  # type: ignore[no-untyped-call]

    if created:
        logger.info(f"Imported Pretix date {event_ref} as event {event.slug}")
    return event, created


def import_pretix_subevent(event_ref: PretixEventRef) -> tuple[Event, bool]:
    """Fetch a single date from Pretix and recreate it in AMY. Returns (event, created)."""
    if existing := find_imported_event(event_ref):
        return existing, False

    client = PretixClient(event_ref.organizer, timeout=IMPORT_TIMEOUT_SECONDS)
    return create_event(event_ref, client.event(event_ref), client.subevent(event_ref))

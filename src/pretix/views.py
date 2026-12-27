import base64
import json
import logging

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from src.pretix.importer import import_pretix_subevent, is_series_imported
from src.pretix.utils import PretixError, PretixEventRef
from src.workshops.utils.access import login_not_required

logger = logging.getLogger("amy")

PRETIX_SUBEVENT_ADDED = "pretix.subevent.added"


def _has_valid_pretix_credentials(request: HttpRequest) -> bool:
    if not settings.PRETIX_WEBHOOK_PASSWORD:
        logger.error("Pretix webhook called, but AMY_PRETIX_WEBHOOK_PASSWORD is not configured.")
        return False

    credentials = f"{settings.PRETIX_WEBHOOK_USERNAME}:{settings.PRETIX_WEBHOOK_PASSWORD}"
    expected = base64.b64encode(credentials.encode()).decode()
    scheme, _, received = request.headers.get("Authorization", "").partition(" ")
    return scheme.lower() == "basic" and constant_time_compare(received, expected)


@login_not_required
@csrf_exempt
@require_POST
def pretix_webhook(request: HttpRequest) -> HttpResponse:
    """Import a newly added date of a Pretix event series.

    Pretix repeats the call for about 3 days unless it receives a 2xx response, so calls that
    are not relevant are accepted, and temporary failures result in 503. Pretix disables the
    webhook after a 410 response, so it must never be returned.

    Docs: https://docs.pretix.eu/dev/api/webhooks.html
    """
    if not _has_valid_pretix_credentials(request):
        return HttpResponse("Invalid credentials.", status=401, headers={"WWW-Authenticate": 'Basic realm="AMY"'})

    try:
        payload = json.loads(request.body)
    except ValueError:
        return HttpResponse("Invalid JSON.", status=400)
    if not isinstance(payload, dict):
        return HttpResponse("Invalid payload.", status=400)

    if payload.get("action") != PRETIX_SUBEVENT_ADDED:
        return HttpResponse("Ignored: unsupported action.")

    organizer, series = payload.get("organizer"), payload.get("event")
    if not isinstance(organizer, str) or not isinstance(series, str) or not is_series_imported(organizer, series):
        return HttpResponse("Ignored: event series is not imported.")

    try:
        subevent_id = int(payload["subevent"])
    except (KeyError, TypeError, ValueError):
        return HttpResponse("Invalid payload.", status=400)

    # The payload is only a trigger: event details are always fetched from the Pretix API.
    event_ref = PretixEventRef(organizer=organizer, event=series, subevent_id=subevent_id)
    try:
        event, created = import_pretix_subevent(event_ref)
    except PretixError:
        logger.exception(f"Could not import Pretix date {event_ref}")
        return HttpResponse("Import failed, try again later.", status=503)

    return HttpResponse(f"{'Created' if created else 'Already exists'}: {event.slug}", status=201 if created else 200)

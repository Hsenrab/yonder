import logging
from datetime import timedelta
from http.client import HTTPException

from azure.core.exceptions import AzureError
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db.models import F
from django.utils import timezone

from shared.actions import action
from yonder.models import PlaceSearchCache, PlaceSearchUsage
from yonder.place_search import azure_maps_search, fake_search

logger = logging.getLogger(__name__)

NOT_WORKING = "Search isn't working right now. You can still type the coordinates."


class MonthlyLimitReached(Exception):
    pass


def _count_call():
    month = timezone.now().date().replace(day=1)
    PlaceSearchUsage.objects.get_or_create(month=month)
    # Check and add in one statement, so two searches can't both take the last call.
    if not PlaceSearchUsage.objects.filter(
        month=month, calls__lt=settings.PLACE_SEARCH_MONTHLY_LIMIT
    ).update(calls=F("calls") + 1):
        next_month = (month + timedelta(days=31)).replace(day=1)
        raise MonthlyLimitReached(
            f"Place search is resting until 1 {next_month:%b}. "
            "You can still type the coordinates."
        )


@action(kind="read", level="owner")
def search_places(person, query):
    """Find up to 5 places by name. Returns (places, message for the person)."""
    query = " ".join(query.split()).casefold()[:200]
    if not query:
        return [], ""
    if settings.PLACE_SEARCH_PROVIDER == "fake":
        return fake_search(query), ""
    if settings.PLACE_SEARCH_PROVIDER != "azure":
        raise ImproperlyConfigured('PLACE_SEARCH_PROVIDER must be "fake" or "azure"')

    oldest = timezone.now() - timedelta(days=settings.PLACE_SEARCH_CACHE_DAYS)
    cached = PlaceSearchCache.objects.filter(query=query, fetched_at__gt=oldest).first()
    if cached:
        return cached.results, ""
    try:
        places = azure_maps_search(query, before_call=_count_call)
    except MonthlyLimitReached as error:
        return [], str(error)
    except (
        AzureError,
        OSError,
        HTTPException,
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
    ):
        logger.warning("Place search failed", exc_info=True)
        return [], NOT_WORKING
    PlaceSearchCache.objects.update_or_create(
        query=query, defaults={"results": places, "fetched_at": timezone.now()}
    )
    return places, ""

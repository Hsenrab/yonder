import io
import json
from datetime import timedelta
from urllib.error import HTTPError, URLError

import pytest
from azure.core.exceptions import ClientAuthenticationError
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder import place_search
from yonder.actions.places import NOT_WORKING, search_places
from yonder.models import PlaceSearchCache, PlaceSearchUsage

pytestmark = [pytest.mark.area_places, pytest.mark.django_db]


def found(name, country="GB"):
    return {
        "poi": {"name": name},
        "address": {"countryCode": country, "freeformAddress": "Fictional Road"},
        "position": {"lat": 51.5, "lon": -2.5},
    }


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


@pytest.fixture
def azure(settings, monkeypatch):
    """Use the Azure Maps provider with no real sign-in or network."""

    class Azure:
        error = None

        def __init__(self):
            self.results = [found("Fictional garden")]
            self.requests = []
            self.timeouts = []

        def get_token(self, scope):
            return type("Token", (), {"token": "pretend"})

        def urlopen(self, request, timeout):
            self.requests.append(request)
            self.timeouts.append(timeout)
            if self.error:
                raise self.error
            return io.BytesIO(json.dumps({"results": self.results}).encode())

    fake = Azure()
    settings.PLACE_SEARCH_PROVIDER = "azure"
    settings.AZURE_MAPS_CLIENT_ID = "pretend-client"
    monkeypatch.setattr(place_search, "_credential", lambda: fake)
    monkeypatch.setattr(place_search, "urlopen", fake.urlopen)
    return fake


def test_fake_provider_is_the_default(owner, settings, monkeypatch):
    monkeypatch.setattr(place_search, "urlopen", None)
    assert settings.PLACE_SEARCH_PROVIDER == "fake"
    assert search_places(owner, "made-up garden") == ([place_search.FAKE_PLACES[0]], "")
    assert search_places(owner, "zzz") == ([], "")
    assert not PlaceSearchUsage.objects.exists()


def test_results_are_uk_first_and_include_abroad(owner, azure, settings):
    settings.PLACE_SEARCH_TIMEOUT_SECONDS = 12
    azure.results = [found("Abroad", "FR")] + [found(f"UK {n}") for n in range(6)]
    places, message = search_places(owner, "garden")
    assert message == ""
    assert [place["name"].split(",")[0] for place in places] == [
        "UK 0",
        "UK 1",
        "UK 2",
        "UK 3",
        "Abroad",
    ]
    assert places[0]["latitude"] == 51.5
    assert places[0]["longitude"] == -2.5
    assert azure.requests[0].get_header("X-ms-client-id") == "pretend-client"
    assert azure.timeouts == [12]


def test_no_results_returns_an_empty_list(owner, azure):
    azure.results = []
    assert search_places(owner, "nowhere") == ([], "")


def test_same_search_is_cached_until_it_expires(owner, azure):
    first = search_places(owner, "Garden")
    assert search_places(owner, "  garden ") == first
    assert len(azure.requests) == 1
    assert PlaceSearchUsage.objects.get().calls == 1

    PlaceSearchCache.objects.update(fetched_at=timezone.now() - timedelta(days=31))
    search_places(owner, "garden")
    assert len(azure.requests) == 2


def test_search_rests_at_the_monthly_limit(owner, azure, settings, monkeypatch):
    settings.PLACE_SEARCH_MONTHLY_LIMIT = 1
    now = timezone.now().replace(year=2027, month=1, day=31)
    monkeypatch.setattr(timezone, "now", lambda: now)
    search_places(owner, "garden")
    assert search_places(owner, "castle") == (
        [],
        "Place search is resting until 1 Feb. You can still type the coordinates.",
    )
    assert len(azure.requests) == 1
    assert search_places(owner, "garden")[0]

    now += timedelta(days=1)
    assert search_places(owner, "castle")[0]


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(),
        URLError("down"),
        HTTPError("https://example.invalid", 503, "", {}, None),
    ],
)
def test_failure_returns_a_friendly_message(owner, azure, error):
    azure.error = error
    assert search_places(owner, "garden") == ([], NOT_WORKING)
    assert not PlaceSearchCache.objects.exists()
    assert len(azure.requests) == 1
    assert PlaceSearchUsage.objects.get().calls == 1


def test_sign_in_failure_does_not_make_or_count_a_request(owner, azure, monkeypatch):
    def fail_token(scope):
        raise ClientAuthenticationError("no sign-in")

    monkeypatch.setattr(azure, "get_token", fail_token)
    assert search_places(owner, "garden") == ([], NOT_WORKING)
    assert not azure.requests
    assert not PlaceSearchUsage.objects.exists()
    assert not PlaceSearchCache.objects.exists()


def test_azure_provider_needs_a_client_id(owner, azure, settings):
    settings.AZURE_MAPS_CLIENT_ID = ""
    with pytest.raises(ImproperlyConfigured, match="AZURE_MAPS_CLIENT_ID"):
        search_places(owner, "garden")
    assert not azure.requests


def test_only_an_owner_can_search():
    viewer = Person.objects.get(email="viewer@example.invalid")
    with pytest.raises(NotAllowed):
        search_places(viewer, "garden")

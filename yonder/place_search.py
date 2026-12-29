"""Place search providers. Only the server talks to Azure Maps."""

import json
from functools import cache
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from azure.identity import DefaultAzureCredential
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

MAX_RESULTS = 5
FAKE_PLACES = [
    {"name": "Made-up Garden, Exampleton, UK", "latitude": 51.5, "longitude": -2.5},
    {"name": "Made-up Castle, Sampleford, UK", "latitude": 54.0, "longitude": -1.5},
    {"name": "Made-up Lighthouse, Abroad", "latitude": 45.0, "longitude": 6.0},
]


@cache
def _credential():
    # One per process, so Azure Identity can cache and refresh the token.
    return DefaultAzureCredential()


def fake_search(query):
    return [place for place in FAKE_PLACES if query in place["name"].casefold()]


def azure_maps_search(query, before_call):
    """Search Azure Maps; before_call runs just before the request is sent."""
    if not settings.AZURE_MAPS_CLIENT_ID:
        raise ImproperlyConfigured(
            "AZURE_MAPS_CLIENT_ID must be set to use the Azure Maps place search"
        )
    token = _credential().get_token("https://atlas.microsoft.com/.default").token
    # Fuzzy search, because Azure's newer geocoding does not find places by name.
    # lat and lon favour the UK without excluding places abroad.
    parameters = urlencode(
        {
            "api-version": "1.0",
            "query": query,
            "limit": 20,
            "language": "en-GB",
            "lat": 54.5,
            "lon": -3,
        }
    )
    request = Request(
        f"https://atlas.microsoft.com/search/fuzzy/json?{parameters}",
        headers={
            "Authorization": f"Bearer {token}",
            "x-ms-client-id": settings.AZURE_MAPS_CLIENT_ID,
        },
    )
    before_call()
    with urlopen(request, timeout=settings.PLACE_SEARCH_TIMEOUT_SECONDS) as response:
        found = json.load(response)["results"]

    uk = [result for result in found if result["address"].get("countryCode") == "GB"]
    abroad = [r for r in found if r["address"].get("countryCode") != "GB"]
    # UK first, keeping one place for the best match abroad.
    chosen = (uk[: MAX_RESULTS - bool(abroad)] + abroad)[:MAX_RESULTS]
    return [_place(result) for result in chosen]


def _place(result):
    names = (
        result.get("poi", {}).get("name"),
        result["address"].get("freeformAddress"),
        result["address"].get("country"),
    )
    return {
        "name": ", ".join(name for name in names if name)[:200],
        "latitude": round(float(result["position"]["lat"]), 6),
        "longitude": round(float(result["position"]["lon"]), 6),
    }

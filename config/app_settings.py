import json
import os

APP_NAME = "yonder"
APP_TITLE = json.loads(r'''"Yonder"''')

# Place search: "fake" answers with made-up places; "azure" calls Azure Maps.
PLACE_SEARCH_PROVIDER = os.environ.get("PLACE_SEARCH_PROVIDER") or "fake"
AZURE_MAPS_CLIENT_ID = os.environ.get("AZURE_MAPS_CLIENT_ID", "")
PLACE_SEARCH_MONTHLY_LIMIT = int(os.environ.get("PLACE_SEARCH_MONTHLY_LIMIT") or 4000)
PLACE_SEARCH_CACHE_DAYS = int(os.environ.get("PLACE_SEARCH_CACHE_DAYS") or 30)
PLACE_SEARCH_TIMEOUT_SECONDS = int(os.environ.get("PLACE_SEARCH_TIMEOUT_SECONDS") or 5)

CSP_ADDITIONS = {
    "connect-src": ["https://tiles.openfreemap.org"],
    "img-src": ["https://tiles.openfreemap.org", "data:"],
}

import pytest
from django.urls import reverse

from shared.access.models import Person
from yonder.actions.activities import create_activity
from yonder.actions.waypoints import archive_waypoint, create_waypoint

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


def test_map_page_uses_shared_located_waypoints(client):
    owner = Person.objects.get(email="owner@example.invalid")
    waypoint = create_waypoint(owner, title="A place", latitude=51, longitude=-1)
    create_activity(owner, title="Visit", start_date="2026-01-01", waypoints=[waypoint])
    create_waypoint(owner, title="No location")
    archived = create_waypoint(owner, title="Archived", latitude=52, longitude=-2)
    archive_waypoint(owner, archived)

    client.post("/dev/people/", {"email": "owner@example.invalid"})
    owner_page = client.get(reverse("map"))
    client.post("/dev/people/", {"email": "viewer@example.invalid"})
    viewer_page = client.get(reverse("map"))

    assert owner_page.context["waypoints"] == viewer_page.context["waypoints"]
    assert owner_page.context["waypoints"] == [
        {
            "title": "A place",
            "type": "waypoint",
            "status": "done",
            "latitude": 51.0,
            "longitude": -1.0,
            "url": reverse("waypoint_detail", args=[waypoint.pk]),
        }
    ]
    assert b'id="map-data"' in viewer_page.content
    assert b"yonder/map.js" in viewer_page.content
    assert b'aria-current="page">Map</a>' in viewer_page.content
    policy = {
        parts[0]: parts[1:]
        for directive in viewer_page["Content-Security-Policy"].split(";")
        if (parts := directive.split())
    }
    assert policy["connect-src"] == ["'self'", "https://tiles.openfreemap.org"]


def test_map_page_requires_sign_in_and_get(client):
    assert client.get(reverse("map")).status_code == 302
    client.post("/dev/people/", {"email": "owner@example.invalid"})
    assert client.post(reverse("map")).status_code == 405
    assert client.get(reverse("map")).context["waypoints"] == []

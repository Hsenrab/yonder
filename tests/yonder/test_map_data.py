import pytest
from django.urls import reverse

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder.actions.waypoints import (
    archive_waypoint,
    create_waypoint,
    located_waypoints,
)
from yonder.models import Waypoint

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


def test_map_data_contains_only_located_active_owner_records(client):
    owner = Person.objects.get(email="owner@example.invalid")
    viewer = Person.objects.get(email="viewer@example.invalid")
    waypoint = create_waypoint(owner, title="Fictional garden", latitude=0, longitude=0)
    create_waypoint(owner, title="No location")
    archived = create_waypoint(owner, title="Archived", latitude=51, longitude=-1)
    archive_waypoint(owner, archived)
    Waypoint.objects.create(
        title="Not the owner's", latitude=52, longitude=-2, created_by=viewer
    )

    client.post("/dev/people/", {"email": owner.email})
    response = client.get(reverse("map_data"))
    assert response.status_code == 200
    assert response.json() == [
        {
            "title": "Fictional garden",
            "type": "waypoint",
            "status": "to do",
            "latitude": 0.0,
            "longitude": 0.0,
            "url": reverse("waypoint_detail", args=[waypoint.pk]),
        }
    ]

    client.post("/dev/people/", {"email": viewer.email})
    assert client.get(reverse("map_data")).json() == response.json()


def test_map_data_requires_active_person_and_get(client):
    assert client.get(reverse("map_data")).status_code == 302
    client.post("/dev/people/", {"email": "owner@example.invalid"})
    assert client.post(reverse("map_data")).status_code == 405
    owner = Person.objects.get(email="owner@example.invalid")
    owner.active = False
    owner.save()
    assert client.get(reverse("map_data")).status_code == 403
    with pytest.raises(NotAllowed):
        located_waypoints(owner)

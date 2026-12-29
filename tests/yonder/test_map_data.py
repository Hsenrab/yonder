import pytest
from django.urls import reverse

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder.actions.activities import create_activity, delete_activity
from yonder.actions.waypoints import (
    archive_waypoint,
    create_waypoint,
    list_waypoints,
    located_waypoints,
)

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


def test_map_data_contains_only_located_active_records_for_every_person(client):
    owner = Person.objects.get(email="owner@example.invalid")
    viewer = Person.objects.get(email="viewer@example.invalid")
    former_owner = Person.objects.create(
        email="former-owner@example.invalid", level=Person.Level.OWNER
    )
    waypoint = create_waypoint(owner, title="Fictional garden", latitude=0, longitude=0)
    former_owner_waypoint = create_waypoint(
        former_owner, title="Former owner's place", latitude=1, longitude=1
    )
    former_owner.level = Person.Level.VIEW_ONLY
    former_owner.save(update_fields=["level"])
    create_waypoint(owner, title="No location")
    archived = create_waypoint(owner, title="Archived", latitude=51, longitude=-1)
    archive_waypoint(owner, archived)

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
        },
        {
            "title": "Former owner's place",
            "type": "waypoint",
            "status": "to do",
            "latitude": 1.0,
            "longitude": 1.0,
            "url": reverse("waypoint_detail", args=[former_owner_waypoint.pk]),
        },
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


def test_map_data_updates_when_activity_is_added_and_deleted(client):
    owner = Person.objects.get(email="owner@example.invalid")
    waypoint = create_waypoint(owner, title="Place", latitude=51, longitude=-1)
    client.post("/dev/people/", {"email": owner.email})
    assert client.get(reverse("map_data")).json()[0]["status"] == "to do"

    activity = create_activity(
        owner, title="Visit", start_date="2026-01-01", waypoints=[waypoint]
    )
    assert client.get(reverse("map_data")).json()[0]["status"] == "done"
    delete_activity(
        owner, {"id": activity.pk, "version": activity.changed_at.isoformat()}
    )
    assert client.get(reverse("map_data")).json()[0]["status"] == "to do"


def test_waypoint_reads_use_annotated_activity_counts(django_assert_num_queries):
    owner = Person.objects.get(email="owner@example.invalid")
    to_do = create_waypoint(owner, title="To do", latitude=51, longitude=-1)
    done = create_waypoint(owner, title="Done", latitude=52, longitude=-2)
    create_activity(owner, title="Visit", start_date="2026-01-01", waypoints=[done])

    with django_assert_num_queries(1):
        map_data = located_waypoints(owner)
    assert [item["status"] for item in map_data] == ["done", "to do"]

    with django_assert_num_queries(2):
        waypoints, total = list_waypoints(owner)
        statuses = {waypoint.title: waypoint.status for waypoint in waypoints}
    assert total == 2
    assert statuses == {to_do.title: "to do", done.title: "done"}

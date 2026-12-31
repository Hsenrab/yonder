import pytest
from django.urls import reverse

from shared.access.models import Person
from yonder.actions.activities import create_activity
from yonder.actions.waypoints import archive_waypoint, create_waypoint, mark_waypoint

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


def test_reset_map_clears_filters_without_javascript(client):
    owner = Person.objects.get(email="owner@example.invalid")
    create_waypoint(owner, title="A waypoint", latitude=51, longitude=-1)
    create_activity(owner, title="An activity", start_date="2026-01-01")
    client.post("/dev/people/", {"email": "owner@example.invalid"})

    response = client.get(
        reverse("map"), {"type": "waypoint", "status": "done", "reset": "1"}
    )
    assert response.context["record_type"] == response.context["status"] == ""
    assert [item.title for item in response.context["located"]] == ["A waypoint"]
    assert [item.title for item in response.context["unlocated_activities"]] == [
        "An activity"
    ]
    assert b'name="reset" value="1">Reset map</button>' in response.content
    assert b"?type=&amp;status=" in response.content


def test_map_remembers_filters_without_javascript(client):
    client.post("/dev/people/", {"email": "owner@example.invalid"})
    remembered = f"{reverse('map')}?type=waypoint&status=to+do&q="

    client.get(reverse("map"), {"type": "waypoint", "status": "to do"})
    assert client.get(reverse("map")).url == remembered

    response = client.get(reverse("map"), {"type": "activity"})
    assert response.context["record_type"] == "activity"
    assert (
        client.get(reverse("map")).url == f"{reverse('map')}?type=activity&status=&q="
    )

    for clear in ({"type": "", "status": ""}, {"reset": "1"}):
        client.get(reverse("map"), {"status": "done"})
        client.get(reverse("map"), clear)
        assert client.get(reverse("map")).status_code == 200


def test_map_filters_keep_cards_and_markers_in_sync_for_every_person(client):
    owner = Person.objects.get(email="owner@example.invalid")
    located_done = create_waypoint(owner, title="Located done", latitude=0, longitude=0)
    create_activity(
        owner, title="Visit", start_date="2026-01-01", waypoints=[located_done]
    )
    unlocated_done = create_waypoint(owner, title="Unlocated done")
    mark_waypoint(owner, unlocated_done, done=True)
    create_waypoint(owner, title="Located to do", latitude=51, longitude=-1)
    create_waypoint(owner, title="Unlocated to do")
    archived = create_waypoint(owner, title="Archived", latitude=52, longitude=-2)
    archive_waypoint(owner, archived)

    for email in ("owner@example.invalid", "viewer@example.invalid"):
        client.post("/dev/people/", {"email": email})
        response = client.get(reverse("map"), {"type": "waypoint", "status": "done"})
        page = response.content.decode()
        assert [item["title"] for item in response.context["waypoints"]] == [
            "Located done"
        ]
        assert (
            client.get(
                reverse("map_data"), {"type": "waypoint", "status": "done"}
            ).json()
            == response.context["waypoints"]
        )
        assert [item.title for item in response.context["located"]] == ["Located done"]
        assert [item.title for item in response.context["unlocated"]] == [
            "Unlocated done"
        ]
        assert "No location yet" in page
        assert page.count("1 / 2 Waypoints") == 2
        assert reverse("waypoint_detail", args=[located_done.pk]) in page
        assert reverse("waypoint_detail", args=[unlocated_done.pk]) in page
        assert "Located to do" not in page
        assert "Unlocated to do" not in page
        assert "Archived" not in page
        assert '<option value="waypoint" selected>' in page
        assert '<option value="done" selected>' in page
        assert 'method="get"' in page

    response = client.get(reverse("map"), {"status": "to do"})
    assert [item["title"] for item in response.context["waypoints"]] == [
        "Located to do"
    ]
    assert (
        client.get(reverse("map_data"), {"status": "to do"}).json()
        == response.context["waypoints"]
    )
    assert [item.title for item in response.context["unlocated"]] == ["Unlocated to do"]
    response = client.get(reverse("map"), {"type": "activity"})
    assert response.context["waypoints"] == []
    assert response.context["located"] == response.context["unlocated"] == []
    assert client.get(reverse("map_data"), {"type": "activity"}).json() == []
    assert "0 / 1 Activities" in response.content.decode()


def test_activities_on_map_and_list_respect_type_not_waypoint_status(client):
    owner = Person.objects.get(email="owner@example.invalid")
    former_owner = Person.objects.create(
        email="former-map-owner@example.invalid", level=Person.Level.OWNER
    )
    waypoint = create_waypoint(owner, title="Waypoint", latitude=51, longitude=-1)
    activity = create_activity(
        former_owner,
        title="Located Activity",
        start_date="2026-03-01",
        end_date="2026-03-02",
        latitude=0,
        longitude=0,
    )
    unlocated = create_activity(
        owner, title="No place Activity", start_date="2026-04-01"
    )
    former_owner.level = Person.Level.VIEW_ONLY
    former_owner.save(update_fields=["level"])

    for email in ("owner@example.invalid", "viewer@example.invalid"):
        client.post("/dev/people/", {"email": email})
        response = client.get(reverse("map"))
        assert response.context["waypoints"] == [
            {
                "title": "Waypoint",
                "type": "waypoint",
                "status": "to do",
                "latitude": 51.0,
                "longitude": -1.0,
                "url": reverse("waypoint_detail", args=[waypoint.pk]),
            },
            {
                "title": "Located Activity",
                "type": "activity",
                "start_date": "2026-03-01",
                "end_date": "2026-03-02",
                "latitude": 0.0,
                "longitude": 0.0,
                "url": reverse("activity_detail", args=[activity.pk]),
            },
        ]
        assert client.get(reverse("map_data")).json() == response.context["waypoints"]
        page = response.content.decode()
        assert reverse("activity_detail", args=[activity.pk]) in page
        assert reverse("activity_detail", args=[unlocated.pk]) in page
        assert page.index("Located Activity") < page.index("No location yet")
        assert page.index("No place Activity") > page.index("No location yet")
        assert "No place name" in page

        for filters in (
            {"type": "activity"},
            {"type": "activity", "status": "done"},
            {"status": "done"},
        ):
            filtered = client.get(reverse("map"), filters)
            assert [item["title"] for item in filtered.context["waypoints"]] == [
                "Located Activity"
            ]
            assert (
                client.get(reverse("map_data"), filters).json()
                == filtered.context["waypoints"]
            )
            assert [
                item.title for item in filtered.context["unlocated_activities"]
            ] == ["No place Activity"]
            assert "Waypoint</a>" not in filtered.content.decode()


@pytest.mark.parametrize("count", [10, 12])
def test_map_activity_sections_fold_after_ten(client, count):
    owner = Person.objects.get(email="owner@example.invalid")
    for index in range(count):
        create_activity(
            owner,
            title=f"Located {index:02}",
            start_date="2026-01-01",
            latitude=51,
            longitude=-1,
        )
        create_activity(owner, title=f"Unlocated {index:02}", start_date="2026-01-01")

    client.post("/dev/people/", {"email": "owner@example.invalid"})
    response = client.get(reverse("map"), {"type": "activity"})
    page = response.content.decode()
    located, unlocated = page.split("<h2>No location yet</h2>")
    for section, label in ((located, "Located"), (unlocated, "Unlocated")):
        assert f"{count} / {2 * count} Activities" in section
        if count == 10:
            assert "Show remaining Activities" not in section
            assert f"{label} 00</a>" in section
        else:
            visible, remaining = section.split("<details>")
            assert "Show remaining Activities (2)</summary>" in remaining
            assert f"{label} 02</a>" in visible
            assert f"{label} 01</a>" not in visible
            assert f"{label} 01</a>" in remaining
            assert f"{label} 00</a>" in remaining
    assert len(response.context["waypoints"]) == count
    assert (
        client.get(reverse("map_data"), {"type": "activity"}).json()
        == response.context["waypoints"]
    )


def test_map_search_matches_both_types_and_locations_with_filters(client):
    owner = Person.objects.get(email="owner@example.invalid")
    create_waypoint(owner, title="Castle", latitude=51, longitude=-1)
    create_waypoint(owner, title="Walk", description="A CASTLE nearby")
    create_waypoint(owner, title="Other")
    create_activity(
        owner,
        title="Castle visit",
        start_date="2026-01-01",
        latitude=52,
        longitude=-2,
    )
    create_activity(owner, title="Tour", notes="castle", start_date="2026-01-01")
    client.post("/dev/people/", {"email": "viewer@example.invalid"})

    response = client.get(reverse("map"), {"q": "castle"})
    assert response.context["total"] == 4
    assert response.context["search_total"] == 5
    assert {item["title"] for item in response.context["waypoints"]} == {
        "Castle",
        "Castle visit",
    }
    assert [item.title for item in response.context["unlocated"]] == ["Walk"]
    assert [item.title for item in response.context["unlocated_activities"]] == ["Tour"]
    assert (
        client.get(reverse("map_data"), {"q": "castle"}).json()
        == response.context["waypoints"]
    )
    assert b"4 / 5 records" in response.content

    response = client.get(
        reverse("map"), {"q": "castle", "type": "waypoint", "status": "done"}
    )
    assert response.context["total"] == 0
    assert b"No records match your search." in response.content
    assert b"Clear search" in response.content
    response = client.get(reverse("map"), {"q": "castle", "status": "done"})
    assert response.context["total"] == 2


def test_map_search_is_remembered_address_wins_and_reset_clears(client):
    client.post("/dev/people/", {"email": "owner@example.invalid"})
    client.get(reverse("map"), {"q": "castle", "type": "activity"})
    assert client.get(reverse("map")).url == "/map/?type=activity&status=&q=castle"
    assert client.get(reverse("map"), {"q": "other"}).context["query"] == "other"
    client.get(reverse("map"), {"reset": "1", "q": "other"})
    assert client.get(reverse("map")).context["query"] == ""


@pytest.mark.parametrize(
    ("name", "create", "fallback"),
    [
        ("waypoint_detail", "waypoint", "/waypoints/"),
        ("activity_detail", "activity", "/activities/"),
    ],
)
def test_detail_back_link_from_map_is_safe(client, name, create, fallback):
    owner = Person.objects.get(email="owner@example.invalid")
    if create == "waypoint":
        record = create_waypoint(owner, title="Castle")
    else:
        record = create_activity(owner, title="Castle", start_date="2026-01-01")
    client.post("/dev/people/", {"email": "viewer@example.invalid"})
    url = reverse(name, args=[record.pk])
    assert client.get(url).context["back_url"] == fallback
    target = "/map/?q=castle&popup=example"
    assert (
        client.get(url, {"from": "map", "return": target}).context["back_url"] == target
    )
    for bad in ("//example.com/map/", "https://example.com/map/", "/waypoints/"):
        assert (
            client.get(url, {"from": "map", "return": bad}).context["back_url"]
            == "/map/"
        )

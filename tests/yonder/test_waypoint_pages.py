import pytest

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder.actions.activities import create_activity
from yonder.actions.waypoints import (
    archive_waypoint,
    bring_back_waypoint,
    create_waypoint,
    edit_waypoint,
    mark_waypoint,
)

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


def sign_in(client, email="owner@example.invalid"):
    client.post("/dev/people/", {"email": email})


def test_waypoint_list_shows_cards_count_and_navigation(client, owner):
    sign_in(client)
    create_waypoint(
        owner,
        title="Walk the Foxglove trail",
        place_name="Lanterncombe",
        latitude=51,
        longitude=-1,
        activity_target=2,
    )
    create_waypoint(owner, title="Make a paper cloud crown")
    archived = create_waypoint(owner, title="Archived walk")
    archive_waypoint(owner, archived)

    response = client.get("/waypoints/")
    page = response.content.decode()

    assert response.status_code == 200
    assert "2 Waypoints" in page
    assert "Walk the Foxglove trail" in page
    assert "Lanterncombe" in page
    assert "Activity target: 2" in page
    assert "Make a paper cloud crown" in page
    assert "No location" in page
    assert "Activity target: 1" not in page
    assert "Archived walk" not in page
    assert 'href="/waypoints/" aria-current="page">Waypoints</a>' in page


def test_waypoint_search_matches_title_and_description_and_counts(client, owner):
    sign_in(client)
    create_waypoint(owner, title="Silver beach walk")
    create_waypoint(owner, title="Coastal visit", description="Find silver shells")
    create_waypoint(owner, title="Moon garden")

    response = client.get("/waypoints/", {"q": "silver"})
    page = response.content.decode()

    assert response.status_code == 200
    assert "2 of 3 Waypoints" in page
    assert "Silver beach walk" in page
    assert "Coastal visit" in page
    assert "Moon garden" not in page
    assert 'name="q" value="silver"' in page
    assert 'method="get"' in page


def test_long_waypoint_lists_fold_remaining_matches(client, owner):
    sign_in(client)
    for number in range(11):
        create_waypoint(owner, title=f"Match {number:02}")
    create_waypoint(owner, title="Other")

    page = client.get("/waypoints/").content.decode()
    visible, remaining = page.split("<details>\n        <summary>Show remaining")
    assert "12 Waypoints" in visible
    assert "Match 09" in visible
    assert "Match 10" not in visible
    assert "Waypoints (2)</summary>" in remaining
    assert "Match 10" in remaining
    assert "Other" in remaining

    page = client.get("/waypoints/", {"q": "Match"}).content.decode()
    visible, remaining = page.split("<details>\n        <summary>Show remaining")
    assert "11 of 12 Waypoints" in visible
    assert "Waypoints (1)</summary>" in remaining
    assert "Match 10" in remaining
    assert "Other" not in page

    page = client.get("/waypoints/", {"q": "Match 0"}).content.decode()
    assert "10 of 12 Waypoints" in page
    assert "Match 09" in page
    assert "Show remaining Waypoints" not in page


def test_waypoint_search_no_matches_shows_search_words(client, owner):
    sign_in(client)
    create_waypoint(owner, title="Moon garden")

    response = client.get("/waypoints/", {"q": "moon <cloud>"})
    page = response.content.decode()

    assert response.status_code == 200
    assert "0 of 1 Waypoints" in page
    assert "No Waypoints match “moon &lt;cloud&gt;”." in page


def test_waypoint_list_empty_state_offers_add_link(client):
    sign_in(client)

    response = client.get("/waypoints/")

    assert response.status_code == 200
    assert b"No Waypoints yet." in response.content
    assert b'href="/waypoints/add/">Add a Waypoint</a>' in response.content


def test_waypoint_detail_shows_description_links_location_and_actions(client, owner):
    sign_in(client)
    waypoint = create_waypoint(
        owner,
        title="Zero point walk",
        description="A description to remember.",
        place_name="Zero Point",
        latitude=0,
        longitude=0,
        activity_target=3,
        links=["https://example.invalid/first", "https://example.invalid/second"],
    )

    response = client.get(f"/waypoints/{waypoint.pk}/")
    page = response.content.decode()

    assert response.status_code == 200
    assert "Zero point walk" in page
    assert "A description to remember." in page
    assert "Zero Point (0.000000, 0.000000)" in page
    assert page.count('target="_blank" rel="noopener noreferrer"') == 2
    assert "Activity target" in page
    assert ">3</dd>" in page
    assert f'href="/waypoints/{waypoint.pk}/edit/">Edit</a>' in page
    assert (
        f'action="/waypoints/{waypoint.pk}/archive/"><button type="submit">Archive</button>'
        in page
    )
    assert 'href="/waypoints/" aria-current="page">Waypoints</a>' in page


def test_waypoint_detail_without_location_says_no_location(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="At home")

    response = client.get(f"/waypoints/{waypoint.pk}/")

    assert response.status_code == 200
    assert b"<dd><small>No location</small></dd>" in response.content


def test_manual_status_page_list_map_and_archive(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Garden", latitude=51, longitude=-1)
    url = f"/waypoints/{waypoint.pk}/"
    mark_url = f"{url}mark/"
    assert b"Mark as done" in client.get(url).content
    assert client.get(mark_url).status_code == 405
    assert client.post(mark_url, {"status": "invalid"}).status_code == 400
    assert client.post(mark_url, {"status": "done"}).url == url
    page = client.get(url).content.decode()
    assert "0 of 1 done" in page and ">Done</span>" in page
    assert "Marked done by hand · " in page and "Mark as not done" in page
    assert "Done" in client.get("/waypoints/").content.decode()
    assert client.get("/map/data/").json()[0]["status"] == "done"
    archive_waypoint(owner, waypoint)
    waypoint.refresh_from_db()
    assert waypoint.status == "archived"
    assert client.post(mark_url, {"status": "done"}).status_code == 404
    bring_back_waypoint(owner, waypoint)
    waypoint.refresh_from_db()
    assert waypoint.status == "done" and waypoint.manual_done_at is not None
    create_activity(owner, title="Visit", start_date="2026-01-01", waypoints=[waypoint])
    page = client.get(url).content.decode()
    assert "1 of 1 done" in page and ">Done</span>" in page and "by hand" not in page
    assert client.post(mark_url, {"status": "to do"}).url == url
    page = client.get(url).content.decode()
    assert "1 of 1 done" in page and ">To do</span>" in page
    assert "Marked not done by hand · " in page
    assert "Mark as done" in page
    assert "To do" in client.get("/waypoints/").content.decode()
    assert client.get("/map/data/").json()[0]["status"] == "to do"


def test_mark_status_requires_active_owner(client, owner):
    waypoint = create_waypoint(owner, title="Shared")
    viewer = Person.objects.get(email="viewer@example.invalid")
    sign_in(client, viewer.email)
    url = f"/waypoints/{waypoint.pk}/"
    assert b"Mark as done" not in client.get(url).content
    assert client.post(f"{url}mark/", {"status": "done"}).status_code == 403
    with pytest.raises(NotAllowed):
        mark_waypoint(viewer, waypoint, done=True)
    owner.active = False
    with pytest.raises(NotAllowed):
        mark_waypoint(owner, waypoint, done=True)
    waypoint.refresh_from_db()
    assert waypoint.manual_done is None


def test_waypoint_detail_with_coordinates_but_no_place_name(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Coordinates", latitude=0, longitude=0)

    response = client.get(f"/waypoints/{waypoint.pk}/")

    assert b"No place name (0.000000, 0.000000)" in response.content
    assert b"No location" not in response.content
    page = client.get("/waypoints/").content
    assert b"No place name" in page
    assert b"No location" not in page


def test_view_only_person_can_read_waypoints(client, owner):
    waypoint = create_waypoint(owner, title="A shared waypoint")
    sign_in(client, "viewer@example.invalid")

    assert client.get("/waypoints/").status_code == 200
    assert client.get(f"/waypoints/{waypoint.pk}/").status_code == 200


def test_archive_cancel_and_bring_back_flow(client, owner):
    sign_in(client)
    waypoint = create_waypoint(
        owner, title="Hidden walk", links=["https://example.invalid/walk"]
    )
    create_waypoint(owner, title="Visible walk")
    archive_url = f"/waypoints/{waypoint.pk}/archive/"
    confirmation_url = client.get(archive_url).url
    page = client.get(confirmation_url).content.decode()
    assert "Archive Hidden walk?" in page
    assert "It keeps its links and you can bring it back." in page
    assert 'class="button--primary"' in page
    assert "button--danger" not in page
    assert ">Cancel</button>" in page
    assert client.post(confirmation_url, {"cancel": "1"}).url == (
        f"/waypoints/{waypoint.pk}/"
    )
    waypoint.refresh_from_db()
    assert not waypoint.archived
    assert client.post(confirmation_url, {"save": "1"}).url == (
        f"/waypoints/{waypoint.pk}/"
    )

    confirmation_url = client.get(archive_url).url
    response = client.post(confirmation_url, {"save": "1"}, follow=True)
    assert b"Waypoint archived" in response.content
    assert b"Hidden walk" not in response.content
    assert b"Hidden walk" not in client.get("/waypoints/", {"q": "Hidden"}).content
    page = client.get("/waypoints/", {"archived": "1"}).content.decode()
    assert "Hidden walk" in page and "Visible walk" not in page
    assert ">Archived</span>" in page
    assert ">Back to Waypoints</a>" in page
    page = client.get(f"/waypoints/{waypoint.pk}/").content.decode()
    assert ">Archived</span>" in page and ">Bring back</button>" in page
    assert "https://example.invalid/walk" in page
    assert ">Edit</a>" not in page and ">Archive</a>" not in page
    response = client.post(f"/waypoints/{waypoint.pk}/bring-back/", follow=True)
    assert b"Waypoint brought back." in response.content
    assert b"Hidden walk" in response.content
    waypoint.refresh_from_db()
    assert not waypoint.archived
    assert waypoint.links.count() == 1


def test_archive_confirmation_is_unique_and_rejects_stale_changes(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Before")
    url = f"/waypoints/{waypoint.pk}/archive/"
    first = client.get(url).url
    second = client.get(url).url
    assert first != second
    edit_waypoint(owner, waypoint, title="After")
    response = client.post(first, {"save": "1"}, follow=True)
    assert b"The Waypoint changed. Please try again." in response.content
    waypoint.refresh_from_db()
    assert not waypoint.archived
    assert b"The Waypoint changed" in client.get(second, follow=True).content


def test_archive_and_bring_back_require_owner_and_post(client, owner):
    waypoint = create_waypoint(owner, title="Shared")
    sign_in(client)
    confirm_url = client.get(f"/waypoints/{waypoint.pk}/archive/").url
    sign_in(client, "viewer@example.invalid")
    assert client.get(f"/waypoints/{waypoint.pk}/archive/").status_code == 403
    assert client.post(confirm_url, {"save": "1"}).status_code == 403
    assert client.post(f"/waypoints/{waypoint.pk}/bring-back/").status_code == 403
    assert b">Archive</a>" not in client.get(f"/waypoints/{waypoint.pk}/").content
    archive_waypoint(owner, waypoint)
    page = client.get(f"/waypoints/{waypoint.pk}/").content
    assert b">Archived</span>" in page and b">Bring back</button>" not in page
    assert client.get("/waypoints/", {"archived": "1"}).status_code == 200
    sign_in(client)
    assert client.get(f"/waypoints/{waypoint.pk}/bring-back/").status_code == 405
    waypoint.refresh_from_db()
    assert waypoint.archived

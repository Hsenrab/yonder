import pytest

from shared.access.models import Person
from yonder.actions.waypoints import archive_waypoint, create_waypoint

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
    assert b'href="#">Add a Waypoint</a>' in response.content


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
    assert (
        '<button class="button--primary" type="button" disabled>Edit</button>' in page
    )
    assert (
        '<button class="button--danger" type="button" disabled>Archive</button>' in page
    )
    assert 'href="/waypoints/" aria-current="page">Waypoints</a>' in page


def test_waypoint_detail_without_location_says_no_location(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="At home")

    response = client.get(f"/waypoints/{waypoint.pk}/")

    assert response.status_code == 200
    assert b"<dd>No location</dd>" in response.content


def test_view_only_person_can_read_waypoints(client, owner):
    waypoint = create_waypoint(owner, title="A shared waypoint")
    sign_in(client, "viewer@example.invalid")

    assert client.get("/waypoints/").status_code == 200
    assert client.get(f"/waypoints/{waypoint.pk}/").status_code == 200

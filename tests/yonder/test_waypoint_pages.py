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
        '<button class="button--danger" type="button" disabled>Archive</button>' in page
    )
    assert 'href="/waypoints/" aria-current="page">Waypoints</a>' in page


def test_waypoint_detail_without_location_says_no_location(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="At home")

    response = client.get(f"/waypoints/{waypoint.pk}/")

    assert response.status_code == 200
    assert b"<dd>No location</dd>" in response.content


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

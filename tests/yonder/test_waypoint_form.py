from decimal import Decimal
from html import unescape

import pytest
from django.core.exceptions import ValidationError

from shared.access.models import Person
from yonder.actions.waypoints import archive_waypoint, create_waypoint
from yonder.forms import WaypointForm
from yonder.models import Waypoint

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


def sign_in(client, email="owner@example.invalid"):
    client.post("/dev/people/", {"email": email})


def test_add_form_saves_without_location_and_shows_result(client):
    sign_in(client)
    page = client.get("/waypoints/add/").content.decode()
    assert "Add a Waypoint" in page
    for field in ("latitude", "longitude"):
        widget = WaypointForm().fields[field].widget
        assert widget.input_type == "text"
        assert widget.attrs.get("inputmode", "text") == "text"
    assert 'href="/waypoints/">Cancel</a>' in page
    response = client.post(
        "/waypoints/add/",
        {
            "title": "Visit a garden",
            "description": "A lovely place",
            "link_1": "https://example.invalid/garden",
            "place_name": "Bath",
            "activity_target": "2",
        },
        follow=True,
    )
    waypoint = Waypoint.objects.get()
    assert response.redirect_chain == [(f"/waypoints/{waypoint.pk}/", 302)]
    assert b"Waypoint saved." in response.content
    assert (waypoint.latitude, waypoint.longitude) == (None, None)
    assert waypoint.place_name == "Bath"
    assert waypoint.activity_target == 2
    assert list(waypoint.links.values_list("url", flat=True)) == [
        "https://example.invalid/garden"
    ]


def test_edit_form_populates_and_saves_all_fields_and_existing_links(client, owner):
    sign_in(client)
    links = [f"https://example.invalid/{i}" for i in range(4)]
    waypoint = create_waypoint(
        owner, title="Before", latitude=0, longitude=0, links=links
    )
    url = f"/waypoints/{waypoint.pk}/edit/"
    page = client.get(url).content.decode()
    assert "Edit Waypoint" in page
    assert 'value="Before"' in page
    assert 'value="https://example.invalid/3"' in page
    assert f'href="/waypoints/{waypoint.pk}/">Cancel</a>' in page
    response = client.post(
        url,
        {
            "title": "After",
            "description": "Changed",
            "place_name": "London",
            "latitude": "51.5",
            "longitude": "-0.1",
            "activity_target": "3",
            **{f"link_{i + 1}": link for i, link in enumerate(links)},
        },
        follow=True,
    )
    waypoint.refresh_from_db()
    assert response.redirect_chain == [(f"/waypoints/{waypoint.pk}/", 302)]
    assert b"Waypoint saved." in response.content
    assert (waypoint.title, waypoint.description, waypoint.place_name) == (
        "After",
        "Changed",
        "London",
    )
    assert (waypoint.latitude, waypoint.longitude, waypoint.activity_target) == (
        Decimal("51.5"),
        Decimal("-0.1"),
        3,
    )
    assert list(waypoint.links.values_list("url", flat=True)) == links


@pytest.mark.parametrize(
    ("latitude", "longitude", "error"),
    [
        ("51", "", "Add both latitude and longitude, or leave both empty"),
        ("", "-1", "Add both latitude and longitude, or leave both empty"),
        ("91", "0", "Latitude must be between -90 and 90."),
        ("-91", "0", "Latitude must be between -90 and 90."),
        ("0", "181", "Longitude must be between -180 and 180."),
        ("0", "-181", "Longitude must be between -180 and 180."),
        ("wrong", "0", "Enter a number."),
    ],
)
def test_invalid_coordinates_keep_input_and_never_save(
    client, owner, latitude, longitude, error
):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Before", latitude=50, longitude=-1)
    for url in ("/waypoints/add/", f"/waypoints/{waypoint.pk}/edit/"):
        response = client.post(
            url,
            {
                "title": "Typed title",
                "latitude": latitude,
                "longitude": longitude,
                "activity_target": "1",
                "link_1": "https://example.invalid/typed",
            },
        )
        page = response.content.decode()
        assert response.status_code == 400
        assert error in page
        assert 'value="Typed title"' in page
        assert response.context["form"]["latitude"].value() == latitude
        assert response.context["form"]["longitude"].value() == longitude
        assert 'value="https://example.invalid/typed"' in page
        assert 'aria-invalid="true"' in page
    waypoint.refresh_from_db()
    assert Waypoint.objects.count() == 1
    assert (waypoint.title, waypoint.latitude, waypoint.longitude) == ("Before", 50, -1)


def test_invalid_fields_and_view_only_access(client, owner):
    waypoint = create_waypoint(owner, title="Before")
    sign_in(client)
    response = client.post(
        "/waypoints/add/",
        {"title": "", "link_1": "javascript:alert(1)", "activity_target": "0"},
    )
    assert response.status_code == 400
    assert b"There is a problem" in response.content
    assert Waypoint.objects.count() == 1
    sign_in(client, "viewer@example.invalid")
    for url in ("/waypoints/add/", f"/waypoints/{waypoint.pk}/edit/"):
        assert client.get(url).status_code == 403
        assert client.post(url, {"title": "Changed"}).status_code == 403
    assert b"Add a Waypoint" not in client.get("/waypoints/").content
    assert b">Edit</a>" not in client.get(f"/waypoints/{waypoint.pk}/").content
    waypoint.refresh_from_db()
    assert waypoint.title == "Before"


@pytest.mark.parametrize(
    ("latitude", "longitude", "invalid"),
    [("wrong", "0", "latitude"), ("0", "wrong", "longitude")],
)
def test_invalid_coordinate_does_not_add_paired_error(
    client, owner, latitude, longitude, invalid
):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Before", latitude=50, longitude=-1)
    for url in ("/waypoints/add/", f"/waypoints/{waypoint.pk}/edit/"):
        response = client.post(
            url,
            {
                "title": "Example",
                "latitude": latitude,
                "longitude": longitude,
                "activity_target": "1",
            },
        )
        assert response.status_code == 400
        errors = response.context["form"].errors
        assert list(errors) == [invalid]
        assert errors[invalid] == ["Enter a number."]


def test_multiple_errors_share_one_description(client):
    sign_in(client)
    response = client.post("/waypoints/add/", {"title": "", "activity_target": "1"})
    page = response.content.decode()
    assert response.status_code == 400
    assert page.count('id="id_title_error"') == 1
    assert 'aria-describedby="id_title_error"' in page
    assert (
        '<span class="field-error" id="id_title_error">'
        "<span>This field is required.</span> <span>A title is required.</span> "
        "</span>"
    ) in page


def test_paired_coordinate_error_with_other_invalid_model_fields(owner):
    with pytest.raises(ValidationError) as error:
        create_waypoint(owner, title="", latitude=51, activity_target=0)
    assert "activity_target" in error.value.message_dict
    assert error.value.message_dict["latitude"] == [
        "Add both latitude and longitude, or leave both empty"
    ]


def test_missing_and_archived_waypoints_cannot_be_edited(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Archived")
    archive_waypoint(owner, waypoint)
    for url in (f"/waypoints/{waypoint.pk}/edit/", "/waypoints/999999/edit/"):
        assert client.get(url).status_code == 404
        assert client.post(url, {"title": "Changed"}).status_code == 404


@pytest.mark.parametrize(
    ("latitude", "longitude", "field"),
    [("51", "", "latitude"), ("91", "0", "latitude"), ("0", "181", "longitude")],
)
def test_coordinate_errors_match_create_action(owner, latitude, longitude, field):
    form = WaypointForm(
        {
            "title": "Example",
            "activity_target": "1",
            "latitude": latitude,
            "longitude": longitude,
        }
    )
    assert not form.is_valid()
    with pytest.raises(ValidationError) as error:
        create_waypoint(
            owner,
            title="Example",
            latitude=Decimal(latitude) if latitude else None,
            longitude=Decimal(longitude) if longitude else None,
        )
    assert form.errors[field][0] == error.value.message_dict[field][0]


def test_place_search_and_pick_fill_fields_without_saving(client):
    sign_in(client)
    page = client.get("/waypoints/add/").content.decode()
    assert 'hx-get="/waypoints/place-search/"' in page
    assert 'hx-trigger="keyup' not in page
    response = client.get("/waypoints/place-search/", {"place_query": "Made-up"})
    assert response.status_code == 200
    assert response.content.count(b'hx-get="/waypoints/place-pick/"') == 3
    assert b"Microsoft Azure Maps" in response.content

    response = client.get(
        "/waypoints/place-pick/",
        {
            "selected_place_name": "Made-up Garden, Exampleton, UK",
            "selected_latitude": "51.5",
            "selected_longitude": "-2.5",
        },
    )
    page = response.content.decode()
    assert 'value="Made-up Garden, Exampleton, UK"' in page
    assert 'value="51.5"' in page
    assert 'value="-2.5"' in page
    assert 'id="place-preview"' in page
    assert not Waypoint.objects.exists()
    response = client.post(
        "/waypoints/add/",
        {
            "title": "Visit a garden",
            "activity_target": "1",
            "place_name": "Made-up Garden, Exampleton, UK",
            "latitude": "51.5",
            "longitude": "-2.5",
        },
    )
    assert response.status_code == 302
    assert Waypoint.objects.get().longitude == Decimal("-2.5")


def test_place_search_no_results_clears_location_and_escapes_query(client):
    sign_in(client)
    response = client.get("/waypoints/place-search/", {"place_query": "<Bth>"})
    page = response.content.decode()
    assert "No places found for ‘&lt;Bth&gt;’" in page
    assert 'id="place-fields" hx-swap-oob="true"' in page
    assert 'id="place-preview"' not in page


@pytest.mark.parametrize(
    "message",
    [
        "Place search is resting until 1 Feb. You can still type the coordinates.",
        "Search isn't working right now. You can still type the coordinates.",
    ],
)
def test_place_search_unavailable_keeps_manual_fields(client, monkeypatch, message):
    sign_in(client)
    monkeypatch.setattr(
        "yonder.views.search_places", lambda person, query: ([], message)
    )
    response = client.get("/waypoints/place-search/", {"place_query": "Bath"})
    assert message in unescape(response.content.decode())
    assert b'hx-swap-oob="true"' not in response.content


def test_place_search_access_and_invalid_pick(client):
    sign_in(client)
    for latitude in ("91", "wrong", ""):
        response = client.get(
            "/waypoints/place-pick/",
            {
                "selected_place_name": "Example",
                "selected_latitude": latitude,
                "selected_longitude": "0",
            },
        )
        assert response.status_code == 400
    sign_in(client, "viewer@example.invalid")
    for url in ("/waypoints/place-search/", "/waypoints/place-pick/"):
        assert client.get(url).status_code == 403

from datetime import date

import pytest

from shared.access.models import Person
from yonder.actions.activities import create_activity, edit_activity
from yonder.actions.waypoints import archive_waypoint, create_waypoint
from yonder.models import Activity

pytestmark = [pytest.mark.area_yonder, pytest.mark.django_db]


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


def sign_in(client, email="owner@example.invalid"):
    client.post("/dev/people/", {"email": email})


def test_list_search_cards_and_remaining(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Garden")
    for day in range(1, 13):
        create_activity(
            owner,
            title=f"Visit {day:02}",
            start_date=date(2026, 12, day),
            end_date=date(2026, 12, 13) if day == 12 else None,
            notes="flowers" if day in (1, 12) else "",
            waypoints=[waypoint] if day == 12 else [],
        )
    page = client.get("/activities/").content.decode()
    visible, remaining = page.split("<details>")
    assert "12 Activities" in visible
    assert visible.index("Visit 12") < visible.index("Visit 11")
    assert "12 Dec 26 – 13 Dec 26" in visible
    assert "No location" in visible and "Garden" in visible
    assert "Visit 02" not in visible and "Visit 02" in remaining
    assert "Show remaining Activities (2)" in remaining
    page = client.get("/activities/", {"q": "flowers"}).content.decode()
    assert "2 of 12 Activities" in page
    assert "Visit 12" in page and "Visit 01" in page and "Visit 11" not in page
    assert (
        "No Activities match"
        in client.get("/activities/", {"q": "absent"}).content.decode()
    )


def test_record_from_waypoint_and_progress(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Explore", activity_target=2)
    for index in range(11):
        create_waypoint(owner, title=f"Other {index:02}")
    url = f"/activities/add/?waypoint={waypoint.pk}"
    response = client.get(url)
    page = response.content.decode()
    assert response.context["form"]["waypoints"].value() == [waypoint.pk]
    assert "Choose linked Waypoints (1 selected)" in page
    summary = page.index("<summary>Choose linked Waypoints")
    assert summary < page.index("Other 10") < page.index("</details>", summary)
    assert "checked" in page
    assert f'href="/waypoints/{waypoint.pk}/">Cancel</a>' in page
    response = client.post(
        url,
        {"title": "First walk", "start_date": "2026-12-08", "waypoints": [waypoint.pk]},
        follow=True,
    )
    activity = Activity.objects.get()
    assert response.redirect_chain == [(f"/activities/{activity.pk}/", 302)]
    assert b"Activity saved." in response.content
    page = client.get(f"/waypoints/{waypoint.pk}/").content.decode()
    assert "1 of 2 done" in page and "To do" in page and "First walk" in page
    assert "Record an Activity" in page
    create_activity(
        owner, title="Second walk", start_date=date(2026, 12, 9), waypoints=[waypoint]
    )
    assert "2 of 2 done" in client.get(f"/waypoints/{waypoint.pk}/").content.decode()
    assert "Done" in client.get(f"/waypoints/{waypoint.pk}/").content.decode()


def test_waypoint_activity_history_folds_after_ten(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Explore")
    for day in range(1, 13):
        create_activity(
            owner,
            title=f"Visit {day:02}",
            start_date=date(2026, 12, day),
            waypoints=[waypoint],
        )

    page = client.get(f"/waypoints/{waypoint.pk}/").content.decode()
    summary = page.index("<summary>Show remaining Activities (2)</summary>")
    details = page.rfind("<details>", 0, summary)
    remaining = page[details : page.index("</details>", summary)]
    visible = page[:details]
    assert "Visit 12" in visible and "Visit 03" in visible
    assert "Visit 02" not in visible and "Visit 02" in remaining
    assert "Show remaining Activities (2)" in page


def test_detail_cards_actions_dates_and_view_only(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Garden", activity_target=2)
    waypoint_url = f"/waypoints/{waypoint.pk}/"
    empty_page = client.get(waypoint_url).content.decode()
    assert 'class="empty-state"' in empty_page
    assert f'href="/activities/add/?waypoint={waypoint.pk}"' in empty_page
    assert empty_page.index("Activity progress") < empty_page.index(
        "No Activities yet."
    )
    assert empty_page.index("No Activities yet.") < empty_page.index("Mark as done")
    assert empty_page.count("button--primary") == 1

    activity = create_activity(
        owner,
        title="Walk",
        start_date=date(2026, 12, 8),
        end_date=date(2026, 12, 9),
        waypoints=[waypoint],
    )
    page = client.get(waypoint_url).content.decode()
    assert 'class="bar bar--compact"' in page
    assert '>Walk</a> · <time datetime="2026-12-08">08 Dec 26</time>' in page
    assert page.index(">To do</span>") < page.index("Activity progress")
    assert page.index("Activity progress") < page.index(">Walk</a>")
    assert page.index(">Walk</a>") < page.index("Mark as done")

    activity_url = f"/activities/{activity.pk}/"
    page = client.get(activity_url).content.decode()
    assert page.count('class="card patterns-section"') == 2
    assert '<time datetime="2026-12-08">08 Dec 26</time>' in page
    assert '<time datetime="2026-12-09">09 Dec 26</time>' in page
    assert f'href="{waypoint_url}">Garden</a>' in page
    assert page.count("button--primary") == 1
    assert page.count("button--danger") == 1
    assert page.index("</article>") < page.index(">Delete</button>")

    sign_in(client, "viewer@example.invalid")
    for url in (waypoint_url, activity_url):
        page = client.get(url).content.decode()
        assert 'class="card patterns-section"' in page
        assert "<button" not in page
        assert "button--primary" not in page
    empty = create_waypoint(owner, title="Empty")
    page = client.get(f"/waypoints/{empty.pk}/").content.decode()
    assert "No Activities yet." in page and "Record an Activity" not in page


def test_form_validation_and_edit_preserves_archived_links(client, owner):
    sign_in(client)
    active = create_waypoint(owner, title="Active")
    archived = create_waypoint(owner, title="Archived")
    activity = create_activity(
        owner,
        title="Before",
        start_date=date(2026, 12, 8),
        waypoints=[active, archived],
    )
    archive_waypoint(owner, archived)
    url = f"/activities/{activity.pk}/edit/"
    page = client.get(url).content.decode()
    assert "Active" in page and "Archived" not in page
    invalid = client.post(
        url,
        {
            "title": "After",
            "start_date": "2026-12-08",
            "end_date": "2026-12-07",
            "latitude": "51",
        },
    )
    assert invalid.status_code == 400
    assert b"End date cannot be before start date." in invalid.content
    assert b"Add both latitude and longitude" in invalid.content
    activity.refresh_from_db()
    assert activity.title == "Before"
    response = client.post(
        url,
        {
            "title": "After",
            "start_date": "2026-12-08",
            "notes": "A note",
            "place_name": "Bath",
            "latitude": "51",
            "longitude": "-1",
        },
        follow=True,
    )
    assert response.status_code == 200
    activity.refresh_from_db()
    assert activity.title == "After"
    assert list(activity.waypoints.all()) == [archived]
    assert b"A note" in response.content and b"Bath" in response.content


def test_delete_confirmation_cancel_stale_and_success(client, owner):
    sign_in(client)
    waypoint = create_waypoint(owner, title="Garden")
    activity = create_activity(
        owner, title="Walk", start_date=date(2026, 12, 8), waypoints=[waypoint]
    )
    start = f"/activities/{activity.pk}/delete/"
    confirm = client.get(start)["Location"]
    page = client.get(confirm).content.decode()
    assert "Garden" in page and "button--danger" in page
    client.post(confirm, {"cancel": "1"})
    assert Activity.objects.filter(pk=activity.pk).exists()
    confirm = client.get(start)["Location"]
    edit_activity(
        owner,
        activity,
        title="Changed",
        start_date=date(2026, 12, 8),
        waypoints=[waypoint],
    )
    response = client.post(confirm, {"save": "1"}, follow=True)
    assert b"The Activity changed" in response.content
    assert Activity.objects.filter(pk=activity.pk).exists()
    confirm = client.get(start)["Location"]
    response = client.post(confirm, {"save": "1"}, follow=True)
    assert b"Activity deleted" in response.content
    assert not Activity.objects.filter(pk=activity.pk).exists()
    assert "0 of 1 done" in client.get(f"/waypoints/{waypoint.pk}/").content.decode()


def test_viewer_can_read_but_not_change(client, owner):
    waypoint = create_waypoint(owner, title="Garden")
    activity = create_activity(
        owner, title="Walk", start_date=date(2026, 12, 8), waypoints=[waypoint]
    )
    sign_in(client, "viewer@example.invalid")
    for url in (
        "/activities/",
        f"/activities/{activity.pk}/",
        f"/waypoints/{waypoint.pk}/",
    ):
        page = client.get(url).content.decode()
        assert "Activities" in page
        assert "Record an Activity" not in page
        assert "Add an Activity" not in page
    for url in (
        "/activities/add/",
        f"/activities/{activity.pk}/edit/",
        f"/activities/{activity.pk}/delete/",
    ):
        assert client.get(url).status_code == 403
        assert client.post(url, {}).status_code in (403, 405)

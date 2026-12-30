from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder.actions.activities import (
    StaleConfirmation,
    create_activity,
    delete_activity,
    edit_activity,
    get_activity,
    list_activities,
    propose_delete_activity,
)
from yonder.actions.waypoints import (
    archive_waypoint,
    bring_back_waypoint,
    create_waypoint,
    located_waypoints,
    mark_waypoint,
)
from yonder.models import Activity, Waypoint
from yonder.sample_data import load_phone_test_waypoints, load_sample_waypoints

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


def confirmation(activity):
    return {"id": activity.pk, "version": activity.changed_at.isoformat()}


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [(None, None), (0, 0), (-90, -180), (90, 180), (51.5, -0.1)],
)
def test_activity_location_accepts_both_or_neither(owner, latitude, longitude):
    activity = create_activity(
        owner,
        title="Walk",
        start_date="2026-03-01",
        latitude=latitude,
        longitude=longitude,
    )
    activity.refresh_from_db()
    assert (
        float(activity.latitude) == latitude
        if latitude is not None
        else activity.latitude is None
    )
    assert (
        float(activity.longitude) == longitude
        if longitude is not None
        else activity.longitude is None
    )


@pytest.mark.parametrize(
    "values",
    [
        {"title": " "},
        {"start_date": "bad date"},
        {"end_date": "2026-02-28"},
        {"latitude": 51},
        {"longitude": 1},
        {"latitude": 91, "longitude": 0},
        {"latitude": -91, "longitude": 0},
        {"latitude": 0, "longitude": 181},
        {"latitude": 0, "longitude": -181},
    ],
)
def test_invalid_activity_does_not_save(owner, values):
    fields = {"title": "Walk", "start_date": "2026-03-01"} | values
    with pytest.raises(ValidationError):
        create_activity(owner, **fields)
    assert not Activity.objects.exists()


@pytest.mark.parametrize(
    "values",
    [
        {"latitude": 1},
        {"latitude": 91, "longitude": 0},
        {"latitude": 0, "longitude": -181},
        {"end_date": date(2026, 2, 28)},
    ],
)
def test_activity_database_constraints_reject_invalid_values(values):
    with pytest.raises(IntegrityError), transaction.atomic():
        Activity.objects.create(title="Walk", start_date=date(2026, 3, 1), **values)


def test_activity_reads_search_order_and_permissions(owner):
    viewer = Person.objects.get(email="viewer@example.invalid")
    other_owner = Person.objects.create(
        email="other@example.invalid", level=Person.Level.OWNER
    )
    first = create_activity(
        other_owner, title="First walk", start_date="2026-01-01", notes="Garden"
    )
    second = create_activity(owner, title="Garden visit", start_date="2026-02-01")
    assert list_activities(viewer) == [second, first]
    assert list_activities(viewer, " GARDEN ") == [second, first]
    assert list_activities(viewer, "missing") == []
    assert get_activity(viewer, first.pk) == first
    assert get_activity(viewer, 99999) is None
    inputs = confirmation(first)
    for action, args, kwargs in [
        (create_activity, (), {"title": "No", "start_date": "2026-01-01"}),
        (edit_activity, (first,), {"title": "No", "start_date": "2026-01-01"}),
        (propose_delete_activity, (inputs,), {}),
        (delete_activity, (inputs,), {}),
    ]:
        with pytest.raises(NotAllowed):
            action(viewer, *args, **kwargs)
    viewer.active = False
    for action, args in [(list_activities, ()), (get_activity, (first.pk,))]:
        with pytest.raises(NotAllowed):
            action(viewer, *args)
    first.refresh_from_db()
    assert first.created_by == first.changed_by == other_owner


def test_links_derive_status_archive_and_map(owner):
    first = create_waypoint(
        owner, title="First", latitude=1, longitude=2, activity_target=2
    )
    second = create_waypoint(owner, title="Second", latitude=3, longitude=4)
    activity = create_activity(
        owner,
        title="Visit",
        start_date="2026-03-01",
        end_date="2026-03-02",
        notes="A trip",
        waypoints=[first, second],
    )
    assert (first.status, second.status) == ("to do", "done")
    assert [item["status"] for item in located_waypoints(owner)] == ["to do", "done"]
    extra = create_activity(
        owner, title="Again", start_date="2026-04-01", waypoints=[first]
    )
    assert first.status == "done"
    archive_waypoint(owner, first)
    assert first.status == "archived"
    assert set(activity.waypoints.all()) == {first, second}
    bring_back_waypoint(owner, first)
    assert first.status == "done"
    edit_activity(
        owner, activity, title="Changed", start_date="2026-03-01", waypoints=[second]
    )
    assert first.status == "to do"
    assert second.status == "done"
    edit_activity(owner, activity, title="Unlinked", start_date="2026-03-01")
    assert second.status == "to do"
    assert not activity.waypoints.exists()
    assert activity.created_by == activity.changed_by == owner
    delete_activity(owner, confirmation(extra))
    assert Waypoint.objects.count() == 2
    assert first.status == "to do"


def test_manual_status_is_cleared_by_new_linked_activity(owner):
    first = create_waypoint(owner, title="First", activity_target=2)
    other = create_waypoint(owner, title="Other")
    mark_waypoint(owner, first, done=True)
    mark_waypoint(owner, other, done=True)
    create_activity(owner, title="Unlinked", start_date="2026-01-01")
    first.refresh_from_db()
    assert first.status == "done" and first.manual_done_at is not None
    create_activity(owner, title="Visit", start_date="2026-01-01", waypoints=[first])
    first.refresh_from_db()
    other.refresh_from_db()
    assert first.status == "to do"
    assert first.manual_done is None and first.manual_done_at is None
    assert other.status == "done" and other.manual_done_at is not None


def test_edit_and_delete_clear_manual_status_for_affected_waypoints(owner):
    first = create_waypoint(owner, title="First")
    second = create_waypoint(owner, title="Second")
    other = create_waypoint(owner, title="Other")
    activity = create_activity(
        owner, title="Visit", start_date="2026-01-01", waypoints=[first]
    )
    for waypoint in (first, second, other):
        mark_waypoint(owner, waypoint, done=False)
    edit_activity(
        owner, activity, title="Moved", start_date="2026-01-01", waypoints=[second]
    )
    for waypoint in (first, second, other):
        waypoint.refresh_from_db()
    assert first.status == "to do" and first.manual_done is None
    assert second.status == "done" and second.manual_done is None
    assert other.manual_done is False
    mark_waypoint(owner, second, done=False)
    delete_activity(owner, confirmation(activity))
    second.refresh_from_db()
    other.refresh_from_db()
    assert second.status == "to do" and second.manual_done is None
    assert other.manual_done is False


def test_edit_of_existing_link_clears_override_but_invalid_edit_does_not(owner):
    waypoint = create_waypoint(owner, title="Plan")
    activity = create_activity(
        owner, title="Visit", start_date="2026-01-01", waypoints=[waypoint]
    )
    mark_waypoint(owner, waypoint, done=False)
    with pytest.raises(ValidationError):
        edit_activity(
            owner,
            activity,
            title="Invalid",
            start_date="2026-01-01",
            latitude=1,
            waypoints=[waypoint],
        )
    waypoint.refresh_from_db()
    assert waypoint.status == "to do" and waypoint.manual_done is False
    edit_activity(
        owner, activity, title="Changed", start_date="2026-01-01", waypoints=[waypoint]
    )
    waypoint.refresh_from_db()
    assert waypoint.status == "done" and waypoint.manual_done_at is None


def test_invalid_edit_rolls_back_record_and_links(owner):
    waypoint = create_waypoint(owner, title="Plan")
    activity = create_activity(
        owner, title="Before", start_date="2026-03-01", waypoints=[waypoint]
    )
    with pytest.raises(ValidationError):
        edit_activity(
            owner, activity, title="After", start_date="2026-03-01", latitude=1
        )
    activity.refresh_from_db()
    assert activity.title == "Before"
    assert list(activity.waypoints.all()) == [waypoint]


def test_delete_confirmation_rechecks_version(owner):
    waypoint = create_waypoint(owner, title="Plan")
    activity = create_activity(
        owner, title="Visit", start_date="2026-03-01", waypoints=[waypoint]
    )
    inputs = confirmation(activity)
    assert propose_delete_activity(owner, inputs).title == "Delete Visit?"
    edit_activity(
        owner, activity, title="Changed", start_date="2026-03-01", waypoints=[waypoint]
    )
    for action in (propose_delete_activity, delete_activity):
        with pytest.raises(StaleConfirmation):
            action(owner, inputs)
    assert waypoint.status == "done"
    delete_activity(owner, confirmation(activity))
    assert waypoint.status == "to do"
    assert Waypoint.objects.filter(pk=waypoint.pk).exists()
    with pytest.raises(StaleConfirmation):
        propose_delete_activity(owner, confirmation(activity))


def test_sample_activities_are_repeatable_and_cover_statuses(owner):
    load_sample_waypoints(owner)
    assert Activity.objects.count() == 4
    assert Waypoint.objects.get(title="Find the Silver Cloud garden").status == "done"
    assert (
        Waypoint.objects.get(title="Walk the Foxglove Lantern trail").status == "to do"
    )
    assert Activity.objects.filter(waypoints__isnull=True).exists()
    assert Activity.objects.filter(latitude__isnull=True).exists()
    activity = Activity.objects.get(title="A fictional day out")
    edit_activity(
        owner,
        activity,
        title=activity.title,
        start_date=activity.start_date,
        notes="Keep",
    )
    load_sample_waypoints(owner)
    activity.refresh_from_db()
    assert Activity.objects.count() == 4
    assert activity.notes == "Keep"
    load_phone_test_waypoints(owner)
    load_phone_test_waypoints(owner)
    assert (
        Activity.objects.filter(title__startswith="Fictional phone test").count() == 3
    )
    assert (
        Waypoint.objects.get(title="Fictional phone test Waypoint 001").status == "done"
    )

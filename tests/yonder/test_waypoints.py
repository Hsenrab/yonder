from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor

from shared.access.models import Person
from shared.actions import NotAllowed
from yonder.actions.waypoints import (
    archive_waypoint,
    bring_back_waypoint,
    create_waypoint,
    edit_waypoint,
)
from yonder.models import Waypoint
from yonder.sample_data import load_phone_test_waypoints, load_sample_waypoints

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db]


@pytest.fixture
def owner():
    return Person.objects.get(email="owner@example.invalid")


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [(None, None), (0, 0), (-90, -180), (90, 180), (51.5, -0.1)],
)
def test_location_accepts_both_or_neither(owner, latitude, longitude):
    waypoint = create_waypoint(
        owner, title="Example", latitude=latitude, longitude=longitude
    )
    waypoint.refresh_from_db()
    assert waypoint.latitude == (
        Decimal(str(latitude)) if latitude is not None else None
    )
    assert waypoint.longitude == (
        Decimal(str(longitude)) if longitude is not None else None
    )


@pytest.mark.parametrize(
    ("latitude", "longitude", "field"),
    [
        (51, None, "latitude"),
        (None, 0, "latitude"),
        (-91, 0, "latitude"),
        (91, 0, "latitude"),
        (0, -181, "longitude"),
        (0, 181, "longitude"),
    ],
)
def test_invalid_location_is_refused_without_saving(owner, latitude, longitude, field):
    with pytest.raises(ValidationError) as error:
        create_waypoint(owner, title="Example", latitude=latitude, longitude=longitude)
    assert field in error.value.message_dict
    assert not Waypoint.objects.exists()


def test_edit_validates_and_preserves_saved_record_on_error(owner):
    waypoint = create_waypoint(owner, title="Before", latitude=50, longitude=-1)
    with pytest.raises(ValidationError, match="both latitude and longitude"):
        edit_waypoint(owner, waypoint, title="After", latitude=51)
    waypoint.refresh_from_db()
    assert (waypoint.title, waypoint.latitude, waypoint.longitude) == ("Before", 50, -1)
    edit_waypoint(owner, waypoint, title="After", links=["https://example.invalid"])
    waypoint.refresh_from_db()
    assert (waypoint.title, waypoint.latitude, waypoint.longitude) == (
        "After",
        None,
        None,
    )
    assert list(waypoint.links.values_list("url", flat=True)) == [
        "https://example.invalid"
    ]
    assert waypoint.created_by == waypoint.changed_by == owner


@pytest.mark.parametrize(
    "values",
    [
        {"title": " "},
        {"title": "Example", "activity_target": 0},
        {"title": "Example", "activity_target": 1.5},
        {"title": "Example", "links": ["javascript:alert(1)"]},
        {"title": "Example", "links": "https://example.invalid"},
    ],
)
def test_invalid_fields_are_refused(owner, values):
    with pytest.raises(ValidationError):
        create_waypoint(owner, **values)
    assert not Waypoint.objects.exists()


def test_archive_and_bring_back_keep_details(owner):
    waypoint = create_waypoint(
        owner,
        title="Example",
        links=["https://example.invalid/first", "https://example.invalid/second"],
    )
    archive_waypoint(owner, waypoint)
    waypoint.refresh_from_db()
    assert waypoint.archived
    assert list(waypoint.links.values_list("url", flat=True)) == [
        "https://example.invalid/first",
        "https://example.invalid/second",
    ]
    bring_back_waypoint(owner, waypoint)
    waypoint.refresh_from_db()
    assert not waypoint.archived
    assert waypoint.title == "Example"
    assert list(waypoint.links.values_list("url", flat=True)) == [
        "https://example.invalid/first",
        "https://example.invalid/second",
    ]


def test_edit_replaces_links_in_order_and_invalid_edit_preserves_them(owner):
    waypoint = create_waypoint(owner, title="Before", links=["https://example.invalid"])
    links = ["https://example.invalid/b", "https://example.invalid/a"]
    edit_waypoint(owner, waypoint, title="After", links=links)
    assert list(waypoint.links.values_list("url", flat=True)) == links
    with pytest.raises(ValidationError):
        edit_waypoint(owner, waypoint, title="Invalid", links=["not a URL"])
    waypoint.refresh_from_db()
    assert waypoint.title == "After"
    assert list(waypoint.links.values_list("url", flat=True)) == links
    edit_waypoint(owner, waypoint, title="No links")
    assert not waypoint.links.exists()


def test_stale_edit_does_not_restore_archived_waypoint(owner):
    waypoint = create_waypoint(owner, title="Example")
    stale = Waypoint.objects.get(pk=waypoint.pk)
    archive_waypoint(owner, waypoint)
    edit_waypoint(owner, stale, title="Edited")
    waypoint.refresh_from_db()
    assert waypoint.archived
    assert waypoint.title == "Edited"


def test_actions_reject_viewers_and_inactive_owners(owner):
    waypoint = create_waypoint(owner, title="Example")
    viewer = Person.objects.get(email="viewer@example.invalid")
    owner.active = False
    for person in (viewer, owner):
        for action, args, kwargs in (
            (create_waypoint, (), {"title": "No"}),
            (edit_waypoint, (waypoint,), {"title": "No"}),
            (archive_waypoint, (waypoint,), {}),
            (bring_back_waypoint, (waypoint,), {}),
            (load_sample_waypoints, (), {}),
        ):
            with pytest.raises(NotAllowed):
                action(person, *args, **kwargs)
    waypoint.refresh_from_db()
    assert (waypoint.title, waypoint.archived, Waypoint.objects.count()) == (
        "Example",
        False,
        1,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"latitude": 51},
        {"latitude": 91, "longitude": 0},
        {"latitude": 0, "longitude": 181},
        {"activity_target": 0},
    ],
)
def test_database_constraints_reject_invalid_values(values):
    with pytest.raises(IntegrityError), transaction.atomic():
        Waypoint.objects.create(title="Example", **values)


def test_loading_samples_twice_keeps_existing_records(owner):
    load_sample_waypoints(owner)
    assert Waypoint.objects.count() == 20
    assert (
        Waypoint.objects.filter(latitude__isnull=True, longitude__isnull=True).count()
        == 4
    )
    assert Waypoint.objects.filter(archived=True).count() == 2
    assert Waypoint.objects.filter(activity_target=3).count() == 1
    sample_with_links = Waypoint.objects.get(title="Find the Silver Cloud garden")
    assert list(sample_with_links.links.values_list("url", flat=True)) == [
        "https://example.invalid/cloud",
        "https://example.invalid/garden",
    ]
    sample = Waypoint.objects.get(activity_target=3)
    edit_waypoint(
        owner, sample, title=sample.title, description="Keep this", activity_target=3
    )
    load_sample_waypoints(owner)
    assert Waypoint.objects.count() == 20
    assert sample_with_links.links.count() == 2
    sample.refresh_from_db()
    assert sample.description == "Keep this"


def test_phone_test_samples_are_optional_fictional_and_repeatable(owner):
    call_command("load_phone_test_waypoints", owner.email)
    assert Waypoint.objects.count() == 500
    assert Waypoint.objects.filter(latitude__isnull=True).count() == 10
    assert (
        Waypoint.objects.filter(title__startswith="Fictional phone test").count() == 500
    )
    sample = Waypoint.objects.get(title="Fictional phone test Waypoint 001")
    edit_waypoint(owner, sample, title=sample.title, description="Keep this")
    call_command("load_phone_test_waypoints", owner.email)
    assert Waypoint.objects.count() == 500
    sample.refresh_from_db()
    assert sample.description == "Keep this"
    viewer = Person.objects.get(email="viewer@example.invalid")
    with pytest.raises(NotAllowed):
        load_phone_test_waypoints(viewer)
    with pytest.raises(CommandError):
        call_command("load_phone_test_waypoints", viewer.email)


@pytest.mark.django_db(transaction=True)
def test_link_migration_preserves_order_in_both_directions():
    before = ("yonder", "0001_initial")
    after = ("yonder", "0002_remove_waypoint_links_waypointlink")
    executor = MigrationExecutor(connection)
    executor.migrate([before])
    try:
        old_waypoint = executor.loader.project_state([before]).apps.get_model(
            "yonder", "Waypoint"
        )
        urls = ["https://example.invalid/b", "https://example.invalid/a"]
        pk = old_waypoint.objects.create(title="Migrated", links=urls).pk

        executor = MigrationExecutor(connection)
        executor.migrate([after])
        migrated_waypoint = executor.loader.project_state([after]).apps.get_model(
            "yonder", "Waypoint"
        )
        assert (
            list(
                migrated_waypoint.objects.get(pk=pk).links.values_list("url", flat=True)
            )
            == urls
        )

        executor = MigrationExecutor(connection)
        executor.migrate([before])
        old_waypoint = executor.loader.project_state([before]).apps.get_model(
            "yonder", "Waypoint"
        )
        assert old_waypoint.objects.get(pk=pk).links == urls
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

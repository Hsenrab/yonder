from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from shared.actions import action
from shared.import_export import Proposal
from shared.records import stamp
from yonder.models import Activity, Waypoint


def activity_map_data(activities):
    return [
        {
            "title": activity.title,
            "type": "activity",
            "start_date": activity.start_date.isoformat(),
            "end_date": activity.end_date.isoformat() if activity.end_date else None,
            "latitude": float(activity.latitude),
            "longitude": float(activity.longitude),
            "url": reverse("activity_detail", args=[activity.pk]),
        }
        for activity in activities
    ]


@action(kind="read", level="view")
def list_activities(person, query=""):
    """List Activities newest first, optionally searching title and notes."""
    activities = Activity.objects.prefetch_related("waypoints")
    query = query.strip()
    if query:
        activities = activities.filter(
            Q(title__icontains=query) | Q(notes__icontains=query)
        )
    return list(activities.order_by("-start_date", "-id"))


@action(kind="read", level="view")
def get_activity(person, activity_id):
    """Get an Activity and its linked Waypoints."""
    return Activity.objects.prefetch_related("waypoints").filter(pk=activity_id).first()


def _save(activity, person, waypoints):
    waypoints = list(waypoints)
    affected = (
        set(activity.waypoints.values_list("pk", flat=True)) if activity.pk else set()
    )
    affected.update(waypoint.pk for waypoint in waypoints)
    for field in ("latitude", "longitude"):
        value = getattr(activity, field)
        if isinstance(value, float):
            setattr(activity, field, str(value))
    stamp(activity, person)
    activity.full_clean()
    activity.save(
        update_fields=(
            [
                "title",
                "start_date",
                "end_date",
                "notes",
                "place_name",
                "latitude",
                "longitude",
                "changed_by",
                "changed_at",
            ]
            if activity.pk
            else None
        )
    )
    activity.waypoints.set(waypoints)
    _clear_manual_status(person, affected)
    return activity


def _clear_manual_status(person, waypoint_ids):
    Waypoint.objects.filter(pk__in=waypoint_ids, manual_done__isnull=False).update(
        manual_done=None,
        manual_done_at=None,
        changed_by=person,
        changed_at=timezone.now(),
    )


@action(kind="change", level="owner")
@transaction.atomic
def create_activity(
    person,
    *,
    title,
    start_date,
    end_date=None,
    notes="",
    place_name="",
    latitude=None,
    longitude=None,
    waypoints=(),
):
    """Create an Activity."""
    return _save(
        Activity(
            title=title,
            start_date=start_date,
            end_date=end_date,
            notes=notes,
            place_name=place_name,
            latitude=latitude,
            longitude=longitude,
        ),
        person,
        waypoints,
    )


@action(kind="change", level="owner")
@transaction.atomic
def edit_activity(
    person,
    activity,
    *,
    title,
    start_date,
    end_date=None,
    notes="",
    place_name="",
    latitude=None,
    longitude=None,
    waypoints=(),
):
    """Edit an Activity and replace its Waypoint links."""
    activity.title = title
    activity.start_date = start_date
    activity.end_date = end_date
    activity.notes = notes
    activity.place_name = place_name
    activity.latitude = latitude
    activity.longitude = longitude
    return _save(activity, person, waypoints)


class StaleConfirmation(Exception):
    pass


def _delete_candidate(inputs, lock=False):
    activities = Activity.objects
    if lock:
        activities = activities.select_for_update()
    activity = activities.filter(pk=inputs["id"]).first()
    if activity is None or activity.changed_at.isoformat() != inputs["version"]:
        raise StaleConfirmation
    return activity


@action(kind="propose", level="owner")
def propose_delete_activity(person, inputs):
    """Propose deleting an unchanged Activity."""
    activity = _delete_candidate(inputs)
    return Proposal(f"Delete {activity.title}?")


@action(kind="change", level="owner")
@transaction.atomic
def delete_activity(person, inputs):
    """Delete an unchanged Activity without deleting its Waypoints."""
    activity = _delete_candidate(inputs, lock=True)
    waypoint_ids = list(activity.waypoints.values_list("pk", flat=True))
    activity.delete()
    _clear_manual_status(person, waypoint_ids)

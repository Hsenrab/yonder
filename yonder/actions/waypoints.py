from decimal import Decimal

from django.core.exceptions import ValidationError

from shared.actions import action
from shared.records import stamp
from yonder.models import Waypoint


def _save(waypoint, person, update_fields=None):
    if isinstance(waypoint.activity_target, (float, Decimal)):
        raise ValidationError({"activity_target": "Enter a whole number."})
    for field in ("latitude", "longitude"):
        value = getattr(waypoint, field)
        if isinstance(value, float):
            setattr(waypoint, field, str(value))
    stamp(waypoint, person)
    waypoint.full_clean()
    waypoint.save(update_fields=update_fields)
    return waypoint


@action(kind="change", level="owner")
def create_waypoint(
    person,
    *,
    title,
    description="",
    links=None,
    place_name="",
    latitude=None,
    longitude=None,
    activity_target=1,
):
    """Create a waypoint."""
    return _save(
        Waypoint(
            title=title,
            description=description,
            links=[] if links is None else links,
            place_name=place_name,
            latitude=latitude,
            longitude=longitude,
            activity_target=activity_target,
        ),
        person,
    )


@action(kind="change", level="owner")
def edit_waypoint(
    person,
    waypoint,
    *,
    title,
    description="",
    links=None,
    place_name="",
    latitude=None,
    longitude=None,
    activity_target=1,
):
    """Edit a waypoint."""
    waypoint.title = title
    waypoint.description = description
    waypoint.links = [] if links is None else links
    waypoint.place_name = place_name
    waypoint.latitude = latitude
    waypoint.longitude = longitude
    waypoint.activity_target = activity_target
    return _save(
        waypoint,
        person,
        update_fields=[
            "title",
            "description",
            "links",
            "place_name",
            "latitude",
            "longitude",
            "activity_target",
            "changed_by",
            "changed_at",
        ],
    )


@action(kind="change", level="owner")
def archive_waypoint(person, waypoint):
    """Archive a waypoint."""
    waypoint.archived = True
    return _save(
        waypoint, person, update_fields=["archived", "changed_by", "changed_at"]
    )


@action(kind="change", level="owner")
def bring_back_waypoint(person, waypoint):
    """Bring back an archived waypoint."""
    waypoint.archived = False
    return _save(
        waypoint, person, update_fields=["archived", "changed_by", "changed_at"]
    )

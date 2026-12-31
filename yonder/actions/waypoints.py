from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from shared.actions import action
from shared.import_export import Proposal
from shared.records import stamp
from yonder.models import Waypoint, WaypointLink


@action(kind="read", level="view")
def located_waypoints(person):
    """Return plain data for located, non-archived Waypoints."""
    waypoints = (
        Waypoint.objects.filter(
            archived=False,
            latitude__isnull=False,
            longitude__isnull=False,
        )
        .annotate(activity_count=Count("activities"))
        .order_by("title", "id")
    )
    return waypoint_map_data(waypoints)


def waypoint_map_data(waypoints):
    return [
        {
            "title": waypoint.title,
            "type": "waypoint",
            "status": waypoint.status,
            "latitude": float(waypoint.latitude),
            "longitude": float(waypoint.longitude),
            "url": reverse("waypoint_detail", args=[waypoint.pk]),
        }
        for waypoint in waypoints
    ]


@action(kind="read", level="view")
def map_waypoints(person, record_type="", status="", query=""):
    waypoints = (
        Waypoint.objects.filter(archived=False)
        .annotate(activity_count=Count("activities"))
        .order_by("title", "id")
    )
    if query:
        waypoints = waypoints.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )
    return [
        waypoint
        for waypoint in waypoints
        if record_type != "activity" and (not status or waypoint.status == status)
    ]


@action(kind="read", level="view")
def list_waypoints(person, query="", archived=False):
    """List Waypoints matching their archive state and a title or description search."""
    query = query.strip()
    all_waypoints = Waypoint.objects.filter(archived=archived)
    waypoints = all_waypoints
    if query:
        waypoints = waypoints.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )
    return (
        list(
            waypoints.annotate(activity_count=Count("activities")).order_by(
                "title", "id"
            )
        ),
        all_waypoints.count(),
    )


@action(kind="read", level="view")
def get_waypoint(person, waypoint_id, archived=False):
    """Get one Waypoint matching its archive state."""
    return (
        Waypoint.objects.annotate(activity_count=Count("activities"))
        .prefetch_related("links", "activities")
        .filter(pk=waypoint_id, archived=archived)
        .first()
    )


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


def _save_with_links(waypoint, person, links, update_fields=None):
    links = [] if links is None else links
    if not isinstance(links, list):
        raise ValidationError({"links": "Enter a list of web links."})
    validate_url = URLValidator(schemes=["http", "https"])
    for link in links:
        try:
            validate_url(link)
        except ValidationError as error:
            raise ValidationError(
                {"links": "Enter valid HTTP or HTTPS web links."}
            ) from error
    _save(waypoint, person, update_fields)
    waypoint.links.all().delete()
    WaypointLink.objects.bulk_create(
        [
            WaypointLink(waypoint=waypoint, url=url, position=position)
            for position, url in enumerate(links)
        ]
    )
    return waypoint


@action(kind="change", level="owner")
@transaction.atomic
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
    return _save_with_links(
        Waypoint(
            title=title,
            description=description,
            place_name=place_name,
            latitude=latitude,
            longitude=longitude,
            activity_target=activity_target,
        ),
        person,
        links,
    )


@action(kind="change", level="owner")
@transaction.atomic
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
    waypoint.place_name = place_name
    waypoint.latitude = latitude
    waypoint.longitude = longitude
    waypoint.activity_target = activity_target
    return _save_with_links(
        waypoint,
        person,
        links,
        update_fields=[
            "title",
            "description",
            "place_name",
            "latitude",
            "longitude",
            "activity_target",
            "changed_by",
            "changed_at",
        ],
    )


class StaleConfirmation(Exception):
    pass


def _archive_candidate(inputs, lock=False):
    waypoints = Waypoint.objects
    if lock:
        waypoints = waypoints.select_for_update()
    waypoint = waypoints.filter(pk=inputs["id"], archived=False).first()
    if waypoint is None or waypoint.changed_at.isoformat() != inputs["version"]:
        raise StaleConfirmation
    return waypoint


@action(kind="propose", level="owner")
def propose_archive_waypoint(person, inputs):
    """Propose archiving an unchanged Waypoint."""
    waypoint = _archive_candidate(inputs)
    return Proposal(f"Archive {waypoint.title}?")


@action(kind="change", level="owner")
def archive_waypoint(person, waypoint, expected=None):
    """Archive a waypoint."""
    if expected is not None:
        waypoint = _archive_candidate(expected, lock=True)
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


@action(kind="change", level="owner")
@transaction.atomic
def mark_waypoint(person, waypoint, *, done):
    """Set a Waypoint's status by hand."""
    waypoint = Waypoint.objects.select_for_update().get(pk=waypoint.pk)
    if waypoint.archived or not isinstance(done, bool):
        raise ValidationError("Choose a status for an active Waypoint.")
    waypoint.manual_done = done
    waypoint.manual_done_at = timezone.now()
    return _save(
        waypoint,
        person,
        update_fields=["manual_done", "manual_done_at", "changed_by", "changed_at"],
    )

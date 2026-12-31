from urllib.parse import urlencode
from uuid import uuid4

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from shared.access.models import Person
from shared.access.views import no_access, require_person
from shared.actions import NotAllowed
from shared.import_export import confirm_flow
from yonder.actions.activities import (
    StaleConfirmation as StaleActivityConfirmation,
)
from yonder.actions.activities import (
    activity_map_data,
    create_activity,
    delete_activity,
    edit_activity,
    get_activity,
    list_activities,
    propose_delete_activity,
)
from yonder.actions.places import search_places
from yonder.actions.waypoints import (
    StaleConfirmation,
    archive_waypoint,
    bring_back_waypoint,
    create_waypoint,
    edit_waypoint,
    get_waypoint,
    list_waypoints,
    map_waypoints,
    mark_waypoint,
    propose_archive_waypoint,
    waypoint_map_data,
)
from yonder.forms import ActivityForm, WaypointForm


def _map_filters(request):
    if request.GET.get("reset") == "1":
        return "", ""
    record_type = request.GET.get("type", "")
    status = request.GET.get("status", "")
    if record_type not in ("waypoint", "activity"):
        record_type = ""
    if status not in ("to do", "done"):
        status = ""
    return record_type, status


def _map_items(person, record_type, status):
    waypoints = map_waypoints(person, record_type, status)
    activities = list_activities(person) if record_type != "waypoint" else []
    return waypoints, activities


def _map_data(waypoints, activities):
    return waypoint_map_data(
        [item for item in waypoints if item.latitude is not None]
    ) + activity_map_data([item for item in activities if item.latitude is not None])


@require_person
@require_http_methods(["GET"])
def map_page(request):
    record_type, status = _map_filters(request)
    if request.GET.get("reset") == "1":
        request.session.pop("map_filters", None)
    elif "type" in request.GET or "status" in request.GET:
        request.session["map_filters"] = {"type": record_type, "status": status}
    else:
        remembered = request.session.get("map_filters", {})
        if any(remembered.values()):
            return redirect(f"{reverse('map')}?{urlencode(remembered)}")
    items, activities = _map_items(request.person, record_type, status)
    located = [waypoint for waypoint in items if waypoint.latitude is not None]
    unlocated = [waypoint for waypoint in items if waypoint.latitude is None]
    located_activities = [item for item in activities if item.latitude is not None]
    unlocated_activities = [item for item in activities if item.latitude is None]
    for waypoint in items:
        waypoint.has_location = waypoint.latitude is not None
        waypoint.show_activity_target = waypoint.activity_target > 1
    return render(
        request,
        "yonder/map.html",
        {
            "waypoints": _map_data(items, activities),
            "located": located,
            "unlocated": unlocated,
            "located_activities": located_activities,
            "unlocated_activities": unlocated_activities,
            "located_count": len(located) + len(located_activities),
            "unlocated_count": len(unlocated) + len(unlocated_activities),
            "total": len(items) + len(activities),
            "record_type": record_type,
            "status": status,
        },
    )


@require_person
@require_http_methods(["GET"])
def map_data(request):
    record_type, status = _map_filters(request)
    waypoints, activities = _map_items(request.person, record_type, status)
    return JsonResponse(_map_data(waypoints, activities), safe=False)


@require_person
def home(request):
    template = "shared/dev_home.html" if settings.DEVELOPMENT else "yonder/home.html"
    return render(
        request, template, {"app_title": settings.APP_TITLE, "person": request.person}
    )


@require_person
def waypoints(request):
    query = request.GET.get("q", "").strip()
    archived = request.GET.get("archived") == "1"
    items, total = list_waypoints(request.person, query, archived=archived)
    for waypoint in items:
        waypoint.has_location = waypoint.latitude is not None
        waypoint.show_activity_target = waypoint.activity_target > 1
    count_text = f"{len(items)} of {total} Waypoints" if query else f"{total} Waypoints"
    return render(
        request,
        "yonder/waypoints.html",
        {
            "waypoints": items,
            "first_waypoints": items[:10],
            "remaining_waypoints": items[10:],
            "remaining_count": max(len(items) - 10, 0),
            "total": total,
            "query": query,
            "count_text": count_text,
            "empty_text": f"No Waypoints match “{query}”.",
            "can_change": request.person.level == Person.Level.OWNER,
            "archived": archived,
        },
    )


@require_person
def waypoint_detail(request, waypoint_id):
    waypoint = get_waypoint(request.person, waypoint_id) or get_waypoint(
        request.person, waypoint_id, archived=True
    )
    if waypoint is None:
        raise Http404
    return render(
        request,
        "yonder/waypoint_detail.html",
        {
            "waypoint": waypoint,
            "has_location": waypoint.latitude is not None,
            "can_change": request.person.level == Person.Level.OWNER,
            "activities": sorted(
                waypoint.activities.all(),
                key=lambda item: (item.start_date, item.pk),
                reverse=True,
            ),
        },
    )


@require_person
@require_http_methods(["GET"])
def activities(request):
    query = request.GET.get("q", "").strip()
    items = list_activities(request.person, query)
    total = len(list_activities(request.person)) if query else len(items)
    return render(
        request,
        "yonder/activities/list.html",
        {
            "activities": items,
            "first_activities": items[:10],
            "remaining_activities": items[10:],
            "remaining_count": max(len(items) - 10, 0),
            "total": total,
            "query": query,
            "count_text": f"{len(items)} of {total} Activities"
            if query
            else f"{total} Activities",
            "empty_text": f"No Activities match “{query}”.",
            "can_change": request.person.level == Person.Level.OWNER,
        },
    )


@require_person
@require_http_methods(["GET"])
def activity_detail(request, activity_id):
    activity = get_activity(request.person, activity_id)
    if activity is None:
        raise Http404
    return render(
        request,
        "yonder/activities/detail.html",
        {
            "activity": activity,
            "can_change": request.person.level == Person.Level.OWNER,
        },
    )


@require_person
@require_http_methods(["GET", "POST"])
def activity_form(request, activity_id=None):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    activity = None
    initial = {}
    waypoint = None
    if activity_id is not None:
        activity = get_activity(request.person, activity_id)
        if activity is None:
            raise Http404
        initial = {
            name: getattr(activity, name)
            for name in ActivityForm.Meta.fields
            if name != "waypoints"
        }
        initial["waypoints"] = [
            w.pk for w in activity.waypoints.all() if not w.archived
        ]
    elif request.GET.get("waypoint"):
        try:
            waypoint_id = int(request.GET["waypoint"])
        except ValueError:
            raise Http404 from None
        waypoint = get_waypoint(request.person, waypoint_id)
        if waypoint is None:
            raise Http404
        initial["waypoints"] = [waypoint.pk]
    form = ActivityForm(
        request.POST if request.method == "POST" else None, initial=initial
    )
    if request.method == "POST" and form.is_valid():
        try:
            values = form.action_values()
            if activity:
                values["waypoints"] = list(values["waypoints"]) + [
                    w for w in activity.waypoints.all() if w.archived
                ]
                activity = edit_activity(request.person, activity, **values)
            else:
                activity = create_activity(request.person, **values)
        except NotAllowed:
            return no_access(request)
        except ValidationError as error:
            for field, errors in error.message_dict.items():
                form.add_error(field if field in form.fields else None, errors)
        else:
            messages.success(request, "Activity saved.")
            return redirect("activity_detail", activity_id=activity.pk)
    cancel_url = (
        reverse("activity_detail", args=[activity.pk])
        if activity
        else reverse("waypoint_detail", args=[waypoint.pk])
        if waypoint
        else reverse("activities")
    )
    return render(
        request,
        "yonder/activities/form.html",
        {
            "form": form,
            "title": "Edit Activity" if activity else "Add an Activity",
            "cancel_url": cancel_url,
        },
        status=400 if form.errors else 200,
    )


@require_person
@require_http_methods(["GET"])
def activity_delete(request, activity_id):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    activity = get_activity(request.person, activity_id)
    if activity is None:
        raise Http404
    token = uuid4()
    request.session[f"delete_activity_{token}"] = {
        "id": activity.pk,
        "version": activity.changed_at.isoformat(),
    }
    return redirect("activity_delete_confirm", activity_id=activity.pk, token=token)


@require_person
@require_http_methods(["GET", "POST"])
def activity_delete_confirm(request, activity_id, token):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    key = f"delete_activity_{token}"
    inputs = request.session.get(key)
    back = reverse("activity_detail", args=[activity_id])
    if inputs and inputs["id"] != activity_id:
        raise Http404
    activity = get_activity(request.person, activity_id)
    lines = []
    if activity:
        names = [waypoint.title for waypoint in activity.waypoints.all()]
        lines = (
            ["This Activity will be unlinked from: " + ", ".join(names) + "."]
            if names
            else ["This Activity is not linked to any Waypoints."]
        )

    def apply(proposal):
        delete_activity(request.person, inputs)
        return {"Activity deleted": 1}

    try:
        response = confirm_flow(
            request,
            lambda values: propose_delete_activity(request.person, values),
            apply,
            key,
            back=back,
            simple={"button_text": "Delete", "danger": True, "lines": lines},
        )
        if request.method == "POST" and "save" in request.POST and inputs:
            return redirect("activities")
        return response
    except StaleActivityConfirmation:
        request.session.pop(key, None)
        messages.warning(request, "The Activity changed. Please try again.")
        return redirect(back if activity else "activities")
    except NotAllowed:
        return no_access(request)


@require_person
@require_http_methods(["GET"])
def waypoint_archive(request, waypoint_id):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    waypoint = get_waypoint(request.person, waypoint_id)
    if waypoint is None:
        raise Http404
    token = uuid4()
    request.session[f"archive_waypoint_{token}"] = {
        "id": waypoint.pk,
        "version": waypoint.changed_at.isoformat(),
    }
    return redirect("waypoint_archive_confirm", waypoint_id=waypoint.pk, token=token)


@require_person
@require_http_methods(["GET", "POST"])
def waypoint_archive_confirm(request, waypoint_id, token):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    key = f"archive_waypoint_{token}"
    inputs = request.session.get(key)
    back = reverse("waypoint_detail", args=[waypoint_id])
    if inputs and inputs["id"] != waypoint_id:
        raise Http404

    def apply(proposal):
        archive_waypoint(request.person, None, expected=inputs)
        return {"Waypoint archived": 1}

    try:
        response = confirm_flow(
            request,
            lambda values: propose_archive_waypoint(request.person, values),
            apply,
            key,
            back=back,
            simple={
                "button_text": "Archive",
                "lines": ["It keeps its links and you can bring it back."],
            },
        )
        if request.method == "POST" and "save" in request.POST and inputs:
            return redirect("waypoints")
        return response
    except StaleConfirmation:
        request.session.pop(key, None)
        messages.warning(request, "The Waypoint changed. Please try again.")
        return redirect(back)
    except NotAllowed:
        return no_access(request)


@require_person
@require_POST
def waypoint_bring_back(request, waypoint_id):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    waypoint = get_waypoint(request.person, waypoint_id, archived=True)
    if waypoint is None:
        raise Http404
    try:
        bring_back_waypoint(request.person, waypoint)
    except NotAllowed:
        return no_access(request)
    messages.success(request, "Waypoint brought back.")
    return redirect("waypoints")


@require_person
@require_POST
def waypoint_mark(request, waypoint_id):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    waypoint = get_waypoint(request.person, waypoint_id)
    if waypoint is None:
        raise Http404
    value = request.POST.get("status")
    if value not in ("done", "to do"):
        return HttpResponseBadRequest("Choose a status.")
    try:
        mark_waypoint(request.person, waypoint, done=value == "done")
    except NotAllowed:
        return no_access(request)
    except ValidationError:
        raise Http404 from None
    return redirect("waypoint_detail", waypoint_id=waypoint.pk)


@require_person
@require_http_methods(["GET"])
def waypoint_place_search(request):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    query = request.GET.get("place_query", "").strip()[:200]
    places, message = search_places(request.person, query)
    return render(
        request,
        "yonder/place_results.html",
        {
            "places": places[:5],
            "query": query,
            "message": message,
            "clear_location": bool(query and not places and not message),
            "form": WaypointForm(),
        },
    )


@require_person
@require_http_methods(["GET"])
def waypoint_place_pick(request):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    fields = ("place_name", "latitude", "longitude")
    form = WaypointForm(
        {
            "title": "Place preview",
            "activity_target": 1,
            **{field: request.GET.get(f"selected_{field}") for field in fields},
        }
    )
    if (
        not form.is_valid()
        or not form.cleaned_data["place_name"]
        or any(form.cleaned_data[field] is None for field in ("latitude", "longitude"))
    ):
        return HttpResponseBadRequest("Choose a place with valid coordinates.")
    values = {field: form.cleaned_data[field] for field in fields}
    return render(
        request,
        "yonder/place_fields.html",
        {"form": WaypointForm(initial=values), "preview": values},
    )


@require_person
@require_http_methods(["GET", "POST"])
def waypoint_form(request, waypoint_id=None):
    if request.person.level != Person.Level.OWNER:
        return no_access(request)
    waypoint = None
    links = []
    initial = {}
    if waypoint_id is not None:
        waypoint = get_waypoint(request.person, waypoint_id)
        if waypoint is None:
            raise Http404
        links = [link.url for link in waypoint.links.all()]
        initial = {
            name: getattr(waypoint, name)
            for name in (
                "title",
                "description",
                "place_name",
                "latitude",
                "longitude",
                "activity_target",
            )
        }
    form = WaypointForm(
        request.POST if request.method == "POST" else None, links=links, initial=initial
    )
    if request.method == "POST" and form.is_valid():
        try:
            values = form.action_values()
            if waypoint:
                waypoint = edit_waypoint(request.person, waypoint, **values)
            else:
                waypoint = create_waypoint(request.person, **values)
        except NotAllowed:
            return no_access(request)
        except ValidationError as error:
            for field, errors in error.message_dict.items():
                form.add_error(field if field in form.fields else None, errors)
        else:
            messages.success(request, "Waypoint saved.")
            return redirect("waypoint_detail", waypoint_id=waypoint.pk)
    return render(
        request,
        "yonder/waypoint_form.html",
        {
            "form": form,
            "title": "Edit Waypoint" if waypoint else "Add a Waypoint",
            "cancel_url": reverse("waypoint_detail", args=[waypoint.pk])
            if waypoint
            else reverse("waypoints"),
        },
        status=400 if form.errors else 200,
    )

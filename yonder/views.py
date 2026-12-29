from uuid import uuid4

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from shared.access.models import Person
from shared.access.views import no_access, require_person
from shared.actions import NotAllowed
from shared.import_export import confirm_flow
from yonder.actions.waypoints import (
    StaleConfirmation,
    archive_waypoint,
    bring_back_waypoint,
    create_waypoint,
    edit_waypoint,
    get_waypoint,
    list_waypoints,
    located_waypoints,
    propose_archive_waypoint,
)
from yonder.forms import WaypointForm


@require_person
@require_http_methods(["GET"])
def map_data(request):
    return JsonResponse(located_waypoints(request.person), safe=False)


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
        },
    )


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

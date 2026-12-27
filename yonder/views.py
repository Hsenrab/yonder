from django.conf import settings
from django.http import Http404
from django.shortcuts import render

from shared.access.views import require_person
from yonder.actions.waypoints import get_waypoint, list_waypoints


@require_person
def home(request):
    template = "shared/dev_home.html" if settings.DEVELOPMENT else "yonder/home.html"
    return render(
        request, template, {"app_title": settings.APP_TITLE, "person": request.person}
    )


@require_person
def waypoints(request):
    query = request.GET.get("q", "").strip()
    items, total = list_waypoints(request.person, query)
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
        },
    )


@require_person
def waypoint_detail(request, waypoint_id):
    waypoint = get_waypoint(request.person, waypoint_id)
    if waypoint is None:
        raise Http404
    return render(
        request,
        "yonder/waypoint_detail.html",
        {
            "waypoint": waypoint,
            "has_location": waypoint.latitude is not None,
        },
    )

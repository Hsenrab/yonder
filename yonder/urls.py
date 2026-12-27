from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("waypoints/", views.waypoints, name="waypoints"),
    path(
        "waypoints/<int:waypoint_id>/",
        views.waypoint_detail,
        name="waypoint_detail",
    ),
]

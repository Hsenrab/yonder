from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("map/data/", views.map_data, name="map_data"),
    path("waypoints/", views.waypoints, name="waypoints"),
    path("waypoints/add/", views.waypoint_form, name="waypoint_add"),
    path(
        "waypoints/<int:waypoint_id>/archive/",
        views.waypoint_archive,
        name="waypoint_archive",
    ),
    path(
        "waypoints/<int:waypoint_id>/archive/<uuid:token>/",
        views.waypoint_archive_confirm,
        name="waypoint_archive_confirm",
    ),
    path(
        "waypoints/<int:waypoint_id>/bring-back/",
        views.waypoint_bring_back,
        name="waypoint_bring_back",
    ),
    path(
        "waypoints/<int:waypoint_id>/edit/",
        views.waypoint_form,
        name="waypoint_edit",
    ),
    path(
        "waypoints/<int:waypoint_id>/",
        views.waypoint_detail,
        name="waypoint_detail",
    ),
]

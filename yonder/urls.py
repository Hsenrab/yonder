from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("map/", views.map_page, name="map"),
    path("map/data/", views.map_data, name="map_data"),
    path("activities/", views.activities, name="activities"),
    path("activities/add/", views.activity_form, name="activity_add"),
    path(
        "activities/<int:activity_id>/", views.activity_detail, name="activity_detail"
    ),
    path(
        "activities/<int:activity_id>/edit/", views.activity_form, name="activity_edit"
    ),
    path(
        "activities/<int:activity_id>/delete/",
        views.activity_delete,
        name="activity_delete",
    ),
    path(
        "activities/<int:activity_id>/delete/<uuid:token>/",
        views.activity_delete_confirm,
        name="activity_delete_confirm",
    ),
    path("waypoints/", views.waypoints, name="waypoints"),
    path("waypoints/add/", views.waypoint_form, name="waypoint_add"),
    path(
        "waypoints/place-search/",
        views.waypoint_place_search,
        name="waypoint_place_search",
    ),
    path(
        "waypoints/place-pick/", views.waypoint_place_pick, name="waypoint_place_pick"
    ),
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
        "waypoints/<int:waypoint_id>/mark/",
        views.waypoint_mark,
        name="waypoint_mark",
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

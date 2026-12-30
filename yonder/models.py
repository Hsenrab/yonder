from datetime import date
from typing import ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models
from django.db.models import Q

from shared.records import Recorded


class Waypoint(Recorded):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    place_name = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90, message="Latitude must be between -90 and 90."),
            MaxValueValidator(90, message="Latitude must be between -90 and 90."),
        ],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180, message="Longitude must be between -180 and 180."),
            MaxValueValidator(180, message="Longitude must be between -180 and 180."),
        ],
    )
    activity_target = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )
    archived = models.BooleanField(default=False)
    manual_done = models.BooleanField(null=True, blank=True)
    manual_done_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=(
                    Q(latitude__isnull=True, longitude__isnull=True)
                    | Q(
                        latitude__isnull=False,
                        longitude__isnull=False,
                        latitude__gte=-90,
                        latitude__lte=90,
                        longitude__gte=-180,
                        longitude__lte=180,
                    )
                ),
                name="waypoint_valid_location",
            ),
            models.CheckConstraint(
                condition=Q(activity_target__gte=1), name="waypoint_positive_target"
            ),
        ]

    def clean(self):
        if not self.title or not self.title.strip():
            raise ValidationError({"title": "A title is required."})

    def clean_fields(self, exclude=None):
        errors = {}
        try:
            super().clean_fields(exclude=exclude)
        except ValidationError as error:
            errors = error.message_dict
        if not {"latitude", "longitude"}.intersection(
            set(exclude or ()) | errors.keys()
        ) and ((self.latitude is None) != (self.longitude is None)):
            errors["latitude"] = "Add both latitude and longitude, or leave both empty"
        if errors:
            raise ValidationError(errors)

    @property
    def status(self):
        if self.archived:
            return "archived"
        if self.manual_done is not None:
            return "done" if self.manual_done else "to do"
        activity_count = getattr(self, "activity_count", None)
        if activity_count is None:
            activity_count = self.activities.count()
        return "done" if activity_count >= self.activity_target else "to do"


class Activity(Recorded):
    title = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    place_name = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90, message="Latitude must be between -90 and 90."),
            MaxValueValidator(90, message="Latitude must be between -90 and 90."),
        ],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180, message="Longitude must be between -180 and 180."),
            MaxValueValidator(180, message="Longitude must be between -180 and 180."),
        ],
    )
    waypoints = models.ManyToManyField(Waypoint, related_name="activities", blank=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=(
                    Q(latitude__isnull=True, longitude__isnull=True)
                    | Q(
                        latitude__isnull=False,
                        longitude__isnull=False,
                        latitude__gte=-90,
                        latitude__lte=90,
                        longitude__gte=-180,
                        longitude__lte=180,
                    )
                ),
                name="activity_valid_location",
            ),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True)
                | Q(end_date__gte=models.F("start_date")),
                name="activity_valid_dates",
            ),
        ]

    def clean(self):
        errors = {}
        if not self.title or not self.title.strip():
            errors["title"] = "A title is required."
        if (
            isinstance(self.start_date, date)
            and isinstance(self.end_date, date)
            and self.end_date < self.start_date
        ):
            errors["end_date"] = "End date cannot be before start date."
        if errors:
            raise ValidationError(errors)

    def clean_fields(self, exclude=None):
        errors = {}
        try:
            super().clean_fields(exclude=exclude)
        except ValidationError as error:
            errors = error.message_dict
        if not {"latitude", "longitude"}.intersection(
            set(exclude or ()) | errors.keys()
        ) and ((self.latitude is None) != (self.longitude is None)):
            errors["latitude"] = "Add both latitude and longitude, or leave both empty"
        if errors:
            raise ValidationError(errors)


class WaypointLink(models.Model):
    waypoint = models.ForeignKey(
        Waypoint, on_delete=models.CASCADE, related_name="links"
    )
    url = models.TextField(validators=[URLValidator(schemes=["http", "https"])])
    position = models.PositiveIntegerField()

    class Meta:
        ordering: ClassVar = ["position", "pk"]


class PlaceSearchCache(models.Model):
    query = models.CharField(max_length=200, unique=True)
    results = models.JSONField()
    fetched_at = models.DateTimeField()


class PlaceSearchUsage(models.Model):
    month = models.DateField(unique=True)
    calls = models.PositiveIntegerField(default=0)

from typing import ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models
from django.db.models import Q

from shared.records import Recorded


class Waypoint(Recorded):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    links = models.JSONField(default=list, blank=True)
    place_name = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    activity_target = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1)]
    )
    archived = models.BooleanField(default=False)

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
        errors = {}
        if not self.title or not self.title.strip():
            errors["title"] = "A title is required."
        if (self.latitude is None) != (self.longitude is None):
            errors["latitude"] = (
                "Enter both latitude and longitude, or leave both empty."
            )
        validate_url = URLValidator(schemes=["http", "https"])
        if not isinstance(self.links, list):
            errors["links"] = "Enter a list of web links."
        else:
            for link in self.links:
                try:
                    validate_url(link)
                except ValidationError:
                    errors["links"] = "Enter valid HTTP or HTTPS web links."
                    break
        if errors:
            raise ValidationError(errors)

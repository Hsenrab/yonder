from typing import ClassVar

from django import forms
from django.core.validators import URLValidator

from yonder.models import Activity, Waypoint


class ActivityForm(forms.ModelForm):
    class Meta:
        model = Activity
        fields = (
            "title",
            "start_date",
            "end_date",
            "notes",
            "place_name",
            "latitude",
            "longitude",
            "waypoints",
        )
        widgets: ClassVar = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "latitude": forms.TextInput(),
            "longitude": forms.TextInput(),
            "waypoints": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["waypoints"].queryset = Waypoint.objects.filter(
            archived=False
        ).order_by("title", "id")
        self.fields["waypoints"].label_from_instance = lambda waypoint: waypoint.title

    def action_values(self):
        return {name: self.cleaned_data[name] for name in self.Meta.fields}


class WaypointForm(forms.ModelForm):
    class Meta:
        model = Waypoint
        fields = (
            "title",
            "description",
            "place_name",
            "latitude",
            "longitude",
            "activity_target",
        )
        widgets: ClassVar = {
            "latitude": forms.TextInput(),
            "longitude": forms.TextInput(),
        }

    def __init__(self, *args, links=(), **kwargs):
        super().__init__(*args, **kwargs)
        for index in range(max(3, len(links))):
            self.fields[f"link_{index + 1}"] = forms.CharField(
                label=f"Link {index + 1}",
                required=False,
                initial=links[index] if index < len(links) else "",
                validators=[URLValidator(schemes=["http", "https"])],
                widget=forms.URLInput,
            )
        self.order_fields(
            ["title", "description"]
            + [name for name in self.fields if name.startswith("link_")]
            + ["place_name", "latitude", "longitude", "activity_target"]
        )

    def action_values(self):
        return {
            **{
                name: self.cleaned_data[name]
                for name in (
                    "title",
                    "description",
                    "place_name",
                    "latitude",
                    "longitude",
                    "activity_target",
                )
            },
            "links": [
                self.cleaned_data[name]
                for name in self.fields
                if name.startswith("link_") and self.cleaned_data[name]
            ],
        }

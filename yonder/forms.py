from typing import ClassVar

from django import forms
from django.core.validators import URLValidator

from yonder.models import Waypoint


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
            "latitude": forms.TextInput(attrs={"inputmode": "decimal"}),
            "longitude": forms.TextInput(attrs={"inputmode": "decimal"}),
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

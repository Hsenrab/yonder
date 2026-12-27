from django import forms
from django.core.validators import URLValidator


class WaypointForm(forms.Form):
    title = forms.CharField(max_length=200)
    description = forms.CharField(required=False, widget=forms.Textarea)
    place_name = forms.CharField(max_length=200, required=False)
    latitude = forms.DecimalField(
        required=False,
        min_value=-90,
        max_value=90,
        max_digits=9,
        decimal_places=6,
        error_messages={
            "min_value": "Latitude must be between -90 and 90.",
            "max_value": "Latitude must be between -90 and 90.",
        },
        widget=forms.TextInput(attrs={"inputmode": "decimal"}),
    )
    longitude = forms.DecimalField(
        required=False,
        min_value=-180,
        max_value=180,
        max_digits=9,
        decimal_places=6,
        error_messages={
            "min_value": "Longitude must be between -180 and 180.",
            "max_value": "Longitude must be between -180 and 180.",
        },
        widget=forms.TextInput(attrs={"inputmode": "decimal"}),
    )
    activity_target = forms.IntegerField(min_value=1, initial=1)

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

    def clean(self):
        cleaned = super().clean()
        latitude = self.data.get("latitude", "").strip()
        longitude = self.data.get("longitude", "").strip()
        if bool(latitude) != bool(longitude):
            self.add_error(
                "latitude", "Add both latitude and longitude, or leave both empty"
            )
        return cleaned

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

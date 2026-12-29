from django.db import transaction

from shared.actions import action
from yonder.actions.waypoints import archive_waypoint, create_waypoint
from yonder.models import Waypoint

SAMPLE_WAYPOINTS = [
    ("Find the Silver Cloud garden", "Cloudmere", 50.72, -4.11),
    ("Walk the Foxglove Lantern trail", "Lanterncombe", 50.91, -3.58),
    ("See the Clockwork Otter sculpture", "Otterwick", 51.13, -2.72),
    ("Explore the Paper Moon orchard", "Moonfold", 51.41, -1.88),
    ("Follow the Blue Kite path", "Kitebourne", 51.62, -0.74),
    ("Visit the Painted Pebble grove", "Pebbleford", 52.04, -4.07),
    ("Discover the Glass Acorn glade", "Acornwych", 52.25, -2.31),
    ("Walk the Copper Feather loop", "Featherley", 52.47, 0.19),
    ("Find the Singing Teapot meadow", "Teapot Hollow", 52.76, -1.62),
    ("Explore the Velvet Badger trail", "Badgerfold", 53.12, -3.42),
    ("See the Dancing Thimble arch", "Thimblewick", 53.44, -2.09),
    ("Visit the Golden Paperboat pond", "Paperboat Vale", 54.03, -0.62),
    ("Walk the Cloudberry Compass path", "Compass Fell", 54.68, -2.72),
    ("Find the Moonlit Button hill", "Buttonbrae", 55.58, -4.33),
    ("Explore the Whispering Mitten wood", "Mittenloch", 56.47, -3.71),
    ("See the Starlight Marmalade cairn", "Marmalade Glen", 57.42, -4.58),
    ("Learn a fictional star dance", "", None, None),
    ("Make a paper cloud crown", "", None, None),
    ("Invent a moonberry recipe", "", None, None),
    ("Draw an imaginary walking map", "", None, None),
]


@action(kind="change", level="owner")
def load_sample_waypoints(person):
    """Create missing fictional sample waypoints without replacing existing records."""
    with transaction.atomic():
        existing = set(Waypoint.objects.values_list("title", flat=True))
        for index, (title, place_name, latitude, longitude) in enumerate(
            SAMPLE_WAYPOINTS
        ):
            if title in existing:
                continue
            waypoint = create_waypoint(
                person,
                title=title,
                place_name=place_name,
                latitude=latitude,
                longitude=longitude,
                links=(
                    ["https://example.invalid/cloud", "https://example.invalid/garden"]
                    if index == 0
                    else []
                ),
                activity_target=3 if index == 1 else 1,
            )
            if index in (18, 19):
                archive_waypoint(person, waypoint)


@action(kind="change", level="owner")
def load_phone_test_waypoints(person):
    """Create a separate fictional dataset for testing a larger map."""
    locations = [(sample[2], sample[3]) for sample in SAMPLE_WAYPOINTS[:16]]
    with transaction.atomic():
        existing = set(Waypoint.objects.values_list("title", flat=True))
        for index in range(500):
            title = f"Fictional phone test Waypoint {index + 1:03}"
            if title in existing:
                continue
            latitude, longitude = locations[index % len(locations)]
            create_waypoint(
                person,
                title=title,
                place_name=f"Imaginary place {index + 1:03}" if index < 490 else "",
                latitude=round(latitude + (index // 16) * 0.003, 6)
                if index < 490
                else None,
                longitude=round(longitude + (index // 16) * 0.003, 6)
                if index < 490
                else None,
            )

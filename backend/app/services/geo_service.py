"""Distance and delivery ETA estimation utilities.

ETA formula (documented):
  travel_minutes = max(8, round(distance_km * 3.5 + 6))
  total_eta_minutes = prep_minutes + travel_minutes

When user coordinates are not provided, the user's city centroid is used as
a transparent fallback coordinate.
"""

import math

CITY_CENTROIDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "chennai": (13.0827, 80.2707),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "mumbai": (19.0760, 72.8777),
    "pune": (18.5204, 73.8567),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius_km * c


def estimate_eta_minutes(
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    city: str,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> int:
    if user_lat is None or user_lng is None:
        centroid = CITY_CENTROIDS.get((city or "").strip().lower())
        if centroid is None:
            # Conservative fallback when city centroid is unknown
            return int(prep_minutes) + 18
        user_lat, user_lng = centroid

    distance_km = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
    # Typical urban delivery scooter speed ~17 km/h (~3.5 min/km) + 6 min handoff
    travel_minutes = max(8, round(distance_km * 3.5 + 6))
    # Cap absurd outliers only if coordinates are misconfigured far outside city
    travel_minutes = min(travel_minutes, 60)
    return int(prep_minutes) + travel_minutes

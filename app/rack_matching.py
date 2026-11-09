"""
Identify the closest rack to a given GPS coordinate using user's phone's location or EXIF. 
The rack is chosen if it is the closest and at least AMBIGUITY_MARGIN_M closer than the 
second closest. Otherwise, the result is ambiguous.
"""
import math
from dataclasses import dataclass, field

EARTH_RADIUS_M = 6_371_000
GPS_IFD_TAG = 0x8825

# Valores iniciales: ajústalos con mediciones reales en el campus.
MAX_DISTANCE_M = 30.0        # distancia máxima razonable de un usuario a "su" rack
AMBIGUITY_MARGIN_M = 10.0    # ventaja mínima del más cercano sobre el segundo
MAX_USABLE_ACCURACY_M = 50.0 # peor precisión de GPS que aceptamos
MAX_CANDIDATES = 3


@dataclass(frozen=True)
class Rack:
    id: str
    name: str
    lat: float
    lon: float
    capacity: int
    area: str = ""


@dataclass(frozen=True)
class Candidate:
    rack: Rack
    distance_m: float


@dataclass(frozen=True)
class MatchResult:
    status: str  # "matched" | "ambiguous" | "no_match"
    reason: str
    candidates: list = field(default_factory=list)

    @property
    def rack(self):
        return self.candidates[0].rack if self.status == "matched" else None


def racks_from_locations(locations):
    """Convierte la lista de data/locations.json (services.get_locations()) en Racks.

    Los racks que todavía no tienen "lat" y "lon" se omiten, así el módulo
    funciona mientras se van midiendo las coordenadas del campus.

    Converts list from locations.json into Racks. Racks that don't have "lat" and "lon" yet are omitted, 
    so the module works while the campus coordinates are being measured.
    """
    racks = []
    for item in locations:
        if item.get("lat") is None or item.get("lon") is None:
            continue
        racks.append(
            Rack(
                id=item["id"],
                name=item["name"],
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                capacity=int(item.get("capacity", 0)),
                area=item.get("area", ""),
            )
        )
    return racks


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def match_rack(
    lat,
    lon,
    racks,
    accuracy_m=None,
    max_distance_m=MAX_DISTANCE_M,
    ambiguity_margin_m=AMBIGUITY_MARGIN_M,
    max_candidates=MAX_CANDIDATES,
):
    """
    Decides which rack corresponds to a coordinate.

    accuracy_m: accuracy reported by the GPS (meters). Widens the radius and the
    ambiguity margin, because with ±15 m you can't distinguish two racks
    separated by 10 m.
    """
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordinates out of range")
    if accuracy_m is not None and not (math.isfinite(accuracy_m) and accuracy_m >= 0):
        raise ValueError("Precision must be a non-negative number")
    if not racks:
        return MatchResult("no_match", "no_racks_configured")

    ranked = sorted(
        (Candidate(r, haversine_m(lat, lon, r.lat, r.lon)) for r in racks),
        key=lambda c: c.distance_m,
    )
    shortlist = ranked[:max_candidates]

    if accuracy_m is not None and accuracy_m > MAX_USABLE_ACCURACY_M:
        return MatchResult("no_match", "gps_too_inaccurate", shortlist)

    slack = accuracy_m or 0.0
    within = [c for c in ranked if c.distance_m <= max_distance_m + slack]

    if not within:
        return MatchResult("no_match", "too_far_from_any_rack", shortlist)
    if len(within) == 1:
        return MatchResult("matched", "single_rack_in_range", within)

    margin = max(ambiguity_margin_m, slack)
    if within[1].distance_m - within[0].distance_m >= margin:
        return MatchResult("matched", "clearly_closest", within[:max_candidates])
    return MatchResult("ambiguous", "several_racks_close", within[:max_candidates])


def _to_degrees(dms):
    d, m, s = (float(x) for x in dms)
    return d + m / 60 + s / 3600


def extract_gps_from_exif(image_path):
    """Returns (lat, lon) from the EXIF GPS data of an image, or None if not available."""
    from PIL import Image

    with Image.open(image_path) as img:
        gps = img.getexif().get_ifd(GPS_IFD_TAG)
    try:
        lat = _to_degrees(gps[2]) * (-1 if gps[1] == "S" else 1)
        lon = _to_degrees(gps[4]) * (-1 if gps[3] == "W" else 1)
    except (KeyError, TypeError, ValueError):
        return None
    return lat, lon

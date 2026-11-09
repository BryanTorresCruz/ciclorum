import pytest
from app.rack_matching import (
    Rack, racks_from_locations, haversine_m, match_rack, extract_gps_from_exif,
)

# Dos racks a ~11 m entre sí y uno lejos.
A = Rack("a", "A", 18.2100, -67.1400, 10)
B = Rack("b", "B", 18.2101, -67.1400, 10)   # ~11 m al norte de A
C = Rack("c", "C", 18.2200, -67.1400, 10)   # ~1.1 km


def test_haversine_known_distance():
    # 0.001 grados de latitud ≈ 111 m
    assert haversine_m(18.0, -67.0, 18.001, -67.0) == pytest.approx(111.2, abs=0.5)


def test_matched_when_clearly_closest():
    r = match_rack(18.20999, -67.1400, [A, B, C])  # pegado a A
    assert r.status == "matched" and r.rack.id == "a"


def test_ambiguous_when_between_two_racks():
    r = match_rack(18.21005, -67.1400, [A, B, C])  # a mitad entre A y B
    assert r.status == "ambiguous"
    assert {c.rack.id for c in r.candidates} == {"a", "b"}


def test_gps_accuracy_widens_margin():
    # Más cerca de A, pero con ±20 m de error no se puede afirmar cuál es.
    r = match_rack(18.20997, -67.1400, [A, B], accuracy_m=20)
    assert r.status == "ambiguous"


def test_no_match_when_far_away():
    r = match_rack(18.2150, -67.1400, [A, B, C])
    assert r.status == "no_match" and r.reason == "too_far_from_any_rack"
    assert r.candidates  # aun así ofrece los más cercanos para elegir a mano


def test_no_match_when_gps_too_inaccurate():
    r = match_rack(18.2100, -67.1400, [A, B], accuracy_m=80)
    assert r.status == "no_match" and r.reason == "gps_too_inaccurate"


def test_invalid_coordinates_raise():
    with pytest.raises(ValueError):
        match_rack(95, 0, [A])


def test_empty_rack_list():
    assert match_rack(18.2, -67.1, []).reason == "no_racks_configured"


def test_racks_from_locations_skips_entries_without_coordinates():
    items = [
        {"id": "x", "name": "X", "area": "Z1", "lat": "18.2", "lon": "-67.1", "capacity": "5"},
        {"id": "y", "name": "Y", "area": "Z2", "capacity": 4},  # todavía sin medir
    ]
    assert racks_from_locations(items) == [Rack("x", "X", 18.2, -67.1, 5, "Z1")]


def test_invalid_accuracy_raises():
    for bad in (float("nan"), float("inf"), -1):
        with pytest.raises(ValueError):
            match_rack(18.21, -67.14, [A], accuracy_m=bad)


def test_exif_gps_roundtrip(tmp_path):
    from PIL import Image
    img = Image.new("RGB", (4, 4))
    exif = Image.Exif()
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "N", (18.0, 12.0, 36.0)   # 18.21
    gps[3], gps[4] = "W", (67.0, 8.0, 24.0)    # -67.14
    p = tmp_path / "f.jpg"
    img.save(p, exif=exif)
    lat, lon = extract_gps_from_exif(p)
    assert lat == pytest.approx(18.21) and lon == pytest.approx(-67.14)


def test_exif_without_gps_returns_none(tmp_path):
    from PIL import Image
    p = tmp_path / "plain.jpg"
    Image.new("RGB", (4, 4)).save(p)
    assert extract_gps_from_exif(p) is None

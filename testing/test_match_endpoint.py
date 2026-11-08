import pytest
from flask import Flask

import app.routes as routes

# Datos propios de la prueba: no dependen de tu data/locations.json real.
LOCATIONS = [
    {"id": "rack-001", "name": "Rack A", "area": "Zona 1", "capacity": 12, "lat": 18.2100, "lon": -67.1400},
    {"id": "rack-002", "name": "Rack B", "area": "Zona 1", "capacity": 8, "lat": 18.2101, "lon": -67.1400},
    {"id": "rack-003", "name": "Rack C", "area": "Zona 2", "capacity": 20, "lat": 18.2200, "lon": -67.1400},
    {"id": "rack-004", "name": "Sin coordenadas", "area": "Zona 3", "capacity": 6},
]


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(routes, "get_locations", lambda: LOCATIONS)
    flask_app = Flask(__name__, template_folder=None)
    flask_app.secret_key = "test"
    flask_app.config.update(TESTING=True, REPORT_DATABASE=":memory:")
    flask_app.register_blueprint(routes.api)
    return flask_app.test_client()


def post(client, **form):
    return client.post("/api/match-rack", data={k: str(v) for k, v in form.items()})


def test_matched(client):
    r = post(client, lat=18.20999, lon=-67.1400, accuracy=5)
    body = r.get_json()
    assert r.status_code == 200
    assert body["status"] == "matched"
    assert body["candidates"][0]["location_id"] == "rack-001"
    assert body["candidates"][0]["area"] == "Zona 1"
    assert r.headers["Cache-Control"] == "no-store"


def test_ambiguous_between_two_racks(client):
    body = post(client, lat=18.21005, lon=-67.1400, accuracy=5).get_json()
    assert body["status"] == "ambiguous"
    assert {c["location_id"] for c in body["candidates"]} == {"rack-001", "rack-002"}


def test_no_match_far_away(client):
    body = post(client, lat=18.2150, lon=-67.1400, accuracy=5).get_json()
    assert body["status"] == "no_match"


def test_racks_without_coordinates_are_ignored(client):
    ids = {c["location_id"] for c in post(client, lat=18.2, lon=-67.14, accuracy=5).get_json()["candidates"]}
    assert "rack-004" not in ids


def test_accuracy_is_optional(client):
    assert post(client, lat=18.20999, lon=-67.1400).status_code == 200


@pytest.mark.parametrize("form", [
    {}, {"lat": "abc", "lon": "-67.1"}, {"lat": 18.2}, {"lat": 95, "lon": 0},
    {"lat": 18.2, "lon": -67.1, "accuracy": "nan"}, {"lat": 18.2, "lon": -67.1, "accuracy": -5},
])
def test_bad_input_returns_400(client, form):
    r = post(client, **form)
    assert r.status_code == 400 and "error" in r.get_json()


def test_endpoint_is_protected_by_the_app_csrf_check(monkeypatch):
    """Usa create_app() real: el POST debe llevar el csrf_token, igual que /api/report.

    Nota: create_app() ejecuta CREATE TABLE IF NOT EXISTS sobre instance/ciclorum.sqlite;
    no modifica datos existentes.
    """
    from app import create_app

    monkeypatch.setattr(routes, "get_locations", lambda: LOCATIONS)
    client = create_app().test_client()
    form = {"lat": "18.20999", "lon": "-67.1400", "accuracy": "5"}

    assert client.post("/api/match-rack", data=form).status_code == 400  # sin token

    with client.session_transaction() as session:
        session["_csrf_token"] = "t" * 32
    ok_form = client.post("/api/match-rack", data={**form, "csrf_token": "t" * 32})
    assert ok_form.status_code == 200 and ok_form.get_json()["status"] == "matched"

    ok_header = client.post("/api/match-rack", data=form, headers={"X-CSRF-Token": "t" * 32})
    assert ok_header.status_code == 200

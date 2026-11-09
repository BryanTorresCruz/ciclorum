"""Testing the evaluate_model script with a fake model that detects white rectangles as bicycles."""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import scripts.evaluate_model as ev  # noqa: E402
import app.services as services  # noqa: E402

MANIFEST_COLUMNS = [
    "image_id", "rack_id", "capture_session", "captured_at", "lighting", "camera_angle", "occupancy_band",
    "capacity", "occupied_positions", "available_positions", "privacy_review", "label_status",
    "labeler", "guide_version", "exclusion_reason",
]


class T:
    def __init__(self, a): self.a = np.array(a, dtype=float)
    def cpu(self): return self
    def numpy(self): return self.a


class Boxes:
    def __init__(self, rows):
        r = np.array(rows, dtype=float).reshape(-1, 6)
        self.cls, self.conf, self.xyxy = T(r[:, 0]), T(r[:, 1]), T(r[:, 2:])


class Result:
    def __init__(self, rows): self.boxes = Boxes(rows)


class BlobDetector:
    """Trata los rectángulos blancos como bicicletas (en el recorte o la vista espejo que reciba)."""
    names = {1: "bicycle"}

    def predict(self, source, **kwargs):
        gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        rows = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w * h > 400:
                rows.append((1, 0.9, x, y, x + w, y + h))
        return [Result(rows)]


def write_image(path, bikes, brightness=60):
    rng = np.random.default_rng(abs(hash(path.name)) % 2**32)
    frame = np.clip(rng.normal(brightness, 10, (480, 800, 3)), 0, 255).astype(np.uint8)
    for i in range(bikes):
        cv2.rectangle(frame, (60 + 120 * i, 100), (140 + 120 * i, 250), (255, 255, 255), -1)
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])


@pytest.fixture()
def dataset(tmp_path, monkeypatch):
    images = tmp_path / "images"
    images.mkdir()
    # (id, rack, session, lighting, angle, band, bikes drawn, labeled occupied, split, brightness)
    spec = [
        ("a.jpg", "rack-a", "s1", "even", "front", "medium", 3, 3, "test", 60),   # exacto
        ("b.jpg", "rack-b", "s2", "low", "oblique", "high", 4, 3, "test", 60),    # error -1
        ("c.jpg", "rack-b", "s3", "even", "front", "high", 4, 2, "test", 60),     # error -2, sin aviso
        ("d.jpg", "rack-a", "s4", "even", "front", "low", 1, 1, "test", 8),       # demasiado oscura -> rechazada
        ("e.jpg", "rack-a", "s5", "even", "front", "low", 2, 2, "train", 60),     # otro split
    ]
    rows, splits = [], []
    for image_id, rack, session, lighting, angle, band, bikes, occupied, split, brightness in spec:
        write_image(images / image_id, bikes, brightness)
        rows.append({
            "image_id": image_id, "rack_id": rack, "capture_session": session, "captured_at": "2026-11-01",
            "lighting": lighting, "camera_angle": angle, "occupancy_band": band, "capacity": 8,
            "occupied_positions": occupied, "available_positions": 8 - occupied, "privacy_review": "clear",
            "label_status": "reviewed", "labeler": "t", "guide_version": "1", "exclusion_reason": "",
        })
        splits.append({"image_id": image_id, "rack_id": rack, "capture_session": session, "split": split})
    manifest, split_file = tmp_path / "manifest.csv", tmp_path / "split_manifest.csv"
    for path, data, columns in ((manifest, rows, MANIFEST_COLUMNS), (split_file, splits, ["image_id", "rack_id", "capture_session", "split"])):
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(data)
    monkeypatch.setattr(services, "_model_paths", lambda: ("fake-model.pt",))
    monkeypatch.setattr(services, "_load_bicycle_detector", lambda path: (BlobDetector(), [1]))
    return {"manifest": manifest, "images": images, "splits": split_file, "out": tmp_path / "out"}


def run(dataset, *extra):
    return ev.main([str(dataset["manifest"]), str(dataset["images"]), "--splits", str(dataset["splits"]),
                    "--output-dir", str(dataset["out"]), "--scan-mode", "standard", *extra])


def load_summary(dataset):
    return json.loads((dataset["out"] / "summary_fake-model_standard.json").read_text())


def test_wilson_interval_known_values():
    low, high = ev.wilson_interval(5, 10)
    assert low == pytest.approx(0.2366, abs=0.001) and high == pytest.approx(0.7634, abs=0.001)
    assert ev.wilson_interval(0, 0) == (None, None)
    assert ev.wilson_interval(10, 10)[1] == 1.0


def test_clear_filter_parsing():
    columns = {"lighting", "camera_angle"}
    assert ev.parse_clear_filters(["lighting=Even, bright", "camera_angle=front"], columns) == {
        "lighting": {"even", "bright"}, "camera_angle": {"front"}}
    with pytest.raises(ValueError):
        ev.parse_clear_filters(["weather=sunny"], columns)
    with pytest.raises(ValueError):
        ev.parse_clear_filters(["lighting"], columns)


def test_scores_only_the_requested_split_and_counts_rejections(dataset, capsys):
    assert run(dataset) == 0
    summary = load_summary(dataset)
    assert summary["images"]["in_split"] == 4          # el de train queda fuera
    assert summary["images"]["processed"] == 3
    assert summary["images"]["rejected_by_quality_checks"] == 1
    assert summary["images"]["rejection_rate"] == 0.25
    acc = summary["all_processed"]
    assert acc["exact"]["k"] == 1 and acc["within_1"]["k"] == 2 and acc["n"] == 3
    assert acc["mae"] == pytest.approx(1.0)             # |0| + |-1| + |-2| / 3
    assert acc["mean_signed_error"] == pytest.approx(-1.0)
    assert "Reminder" in capsys.readouterr().out         # aviso de no ajustar con el test


def test_false_confident_and_per_image_csv(dataset):
    run(dataset)
    summary = load_summary(dataset)
    assert summary["warnings"]["false_confident"] == {"k": 1, "n": 3, "rate": pytest.approx(0.3333, abs=1e-4)}
    with (dataset["out"] / "per_image_fake-model_standard.csv").open(encoding="utf-8") as stream:
        records = {row["image_id"]: row for row in csv.DictReader(stream)}
    assert records["a.jpg"]["predicted_available"] == "5" and records["a.jpg"]["error"] == "0"
    assert records["b.jpg"]["error"] == "-1" and records["c.jpg"]["error"] == "-2"
    assert records["d.jpg"]["rejected"] == "True" and records["d.jpg"]["reject_reason"]
    assert "e.jpg" not in records


def test_clear_subset_and_r6_check(dataset):
    run(dataset, "--clear", "lighting=even", "--clear", "camera_angle=front")
    summary = load_summary(dataset)
    clear = summary["clear_subset"]
    assert clear["n"] == 2 and clear["within_1"]["k"] == 1      # a.jpg acierta, c.jpg no
    assert summary["targets"]["R6_evaluated_on"] == "clear subset"
    assert summary["targets"]["R6_point_estimate_meets_target"] is False


def test_breakdowns_by_rack(dataset):
    run(dataset)
    by_rack = load_summary(dataset)["breakdown"]["rack_id"]
    assert by_rack["rack-a"]["n"] == 1 and by_rack["rack-b"]["n"] == 2
    assert by_rack["rack-b"]["within_1"] == pytest.approx(0.5)


def test_validation_split_can_be_requested(dataset, capsys):
    assert run(dataset, "--split", "train") == 0
    assert load_summary(dataset)["images"]["in_split"] == 1
    assert "Reminder" not in capsys.readouterr().out


def test_both_modes_write_both_files(dataset):
    ev.main([str(dataset["manifest"]), str(dataset["images"]), "--splits", str(dataset["splits"]),
             "--output-dir", str(dataset["out"]), "--scan-mode", "both"])
    for mode in ("standard", "detailed"):
        data = json.loads((dataset["out"] / f"summary_fake-model_{mode}.json").read_text())
        assert data["all_processed"]["exact"]["k"] == 1


def test_stops_cleanly_on_bad_input(dataset, capsys):
    assert run(dataset, "--threshold", "1.5") == 2
    assert run(dataset, "--clear", "nope=1") == 2
    assert run(dataset, "--split", "validation") == 2            # no hay imágenes de validation
    assert "Evaluation stopped" in capsys.readouterr().err


def test_missing_model_gives_a_clear_stop(dataset, monkeypatch, capsys):
    def boom():
        raise RuntimeError("The local YOLO model is not installed.")
    monkeypatch.setattr(services, "_model_paths", boom)
    assert run(dataset) == 2
    assert "not installed" in capsys.readouterr().err

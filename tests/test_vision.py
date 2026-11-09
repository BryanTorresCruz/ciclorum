import importlib.util
from pathlib import Path

import numpy as np
import pytest

# Load the focused vision module directly so these unit tests do not require
# Flask merely to import the app package.
VISION_PATH = Path(__file__).resolve().parents[1] / "app" / "vision.py"
SPEC = importlib.util.spec_from_file_location("ciclorum_vision", VISION_PATH)
vision = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vision)
class_aware_nms = vision.class_aware_nms
decode_yolo_detections = vision.decode_yolo_detections
intersection_over_union = vision.intersection_over_union


def yolo_row(cx, cy, width, height, objectness, class_score, other_score=0.01):
    return [cx, cy, width, height, objectness, class_score, other_score]


def test_confidence_multiplies_objectness_and_class_score():
    outputs = [np.array([yolo_row(0.5, 0.5, 0.2, 0.4, 0.9, 0.8)])]
    detections = decode_yolo_detections(outputs, {0: "bicycle", 1: "car"}, 100, 100, 0.7)

    assert len(detections) == 1
    assert detections[0]["confidence"] == pytest.approx(0.72)
    assert detections[0]["box"] == [40, 30, 60, 70]


def test_non_maximum_suppression_removes_duplicate_overlapping_bikes():
    outputs = [np.array([
        yolo_row(0.50, 0.50, 0.40, 0.40, 0.99, 0.95),
        yolo_row(0.51, 0.50, 0.40, 0.40, 0.95, 0.90),
    ])]
    detections = decode_yolo_detections(outputs, {0: "bicycle", 1: "car"}, 100, 100)

    assert len(detections) == 1
    assert detections[0]["confidence"] == pytest.approx(0.9405)


def test_class_aware_nms_keeps_overlapping_different_vehicle_classes():
    detections = [
        {"label": "bicycle", "confidence": 0.90, "box": [10, 10, 60, 60]},
        {"label": "scooter", "confidence": 0.85, "box": [11, 11, 61, 61]},
    ]

    assert len(class_aware_nms(detections, 0.45)) == 2


def test_unrelated_classes_are_ignored():
    outputs = [np.array([yolo_row(0.5, 0.5, 0.4, 0.4, 0.99, 0.99)])]

    assert decode_yolo_detections(outputs, {0: "car"}, 100, 100) == []


def test_boxes_are_clipped_to_image_boundaries():
    outputs = [np.array([yolo_row(0.05, 0.05, 0.4, 0.4, 0.99, 0.95)])]
    detections = decode_yolo_detections(outputs, {0: "bicycle"}, 100, 80)

    assert detections[0]["box"] == [0, 0, 25, 20]


def test_empty_model_output_does_not_create_detections():
    assert decode_yolo_detections([], {0: "bicycle"}, 100, 100) == []


def test_invalid_threshold_and_dimensions_are_rejected():
    with pytest.raises(ValueError):
        decode_yolo_detections([], {}, 100, 100, confidence_threshold=1.2)
    with pytest.raises(ValueError):
        decode_yolo_detections([], {}, 0, 100)


def test_iou_for_identical_boxes_is_one():
    assert intersection_over_union([0, 0, 10, 10], [0, 0, 10, 10]) == pytest.approx(1.0)

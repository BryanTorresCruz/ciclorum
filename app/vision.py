"""YOLO output decoding and class-aware non-maximum suppression.

The detector counts bicycle/scooter objects, not rack positions. Its output is
therefore only a prototype signal until the rack-specific counting rule has
been validated against manually labelled images.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

import numpy as np

VEHICLE_LABEL_TERMS = ("bicycle", "bike", "scooter")


def intersection_over_union(box_a: Iterable[int], box_b: Iterable[int]) -> float:
    """Return IoU for two pixel-coordinate boxes in (x1, y1, x2, y2) form."""
    ax1, ay1, ax2, ay2 = (float(value) for value in box_a)
    bx1, by1, bx2, by2 = (float(value) for value in box_b)

    intersection_width = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    intersection_height = max(0.0, min(ay2, by2) - max(ay1, by1))
    intersection = intersection_width * intersection_height
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def class_aware_nms(detections: list[dict], threshold: float = 0.45) -> list[dict]:
    """Suppress duplicate boxes without suppressing overlapping different classes."""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("NMS threshold must be between 0 and 1.")

    by_label: dict[str, list[dict]] = defaultdict(list)
    for detection in detections:
        by_label[detection["label"]].append(detection)

    retained = []
    for label_detections in by_label.values():
        pending = sorted(
            label_detections,
            key=lambda item: item["confidence"],
            reverse=True,
        )
        while pending:
            best = pending.pop(0)
            retained.append(best)
            pending = [
                candidate
                for candidate in pending
                if intersection_over_union(best["box"], candidate["box"]) <= threshold
            ]

    return sorted(retained, key=lambda item: item["confidence"], reverse=True)


def decode_yolo_detections(
    outputs,
    labels: dict[int, str],
    image_width: int,
    image_height: int,
    confidence_threshold: float = 0.55,
    nms_threshold: float = 0.45,
) -> list[dict]:
    """Decode Darknet YOLO output rows into unique bicycle/scooter detections.

    Darknet rows follow [center_x, center_y, width, height, objectness,
    class_score_0, ...] with box values normalized to the input image.
    Confidence is calculated as objectness multiplied by the best class score.
    """
    if not 0.0 <= confidence_threshold <= 1.0:
        raise ValueError("Confidence threshold must be between 0 and 1.")
    if image_width <= 0 or image_height <= 0:
        raise ValueError("Image dimensions must be positive.")

    candidates = []
    for output in outputs:
        for row in np.asarray(output):
            row = np.asarray(row, dtype=float).reshape(-1)
            if row.size < 6:
                continue

            class_scores = row[5:]
            class_id = int(np.argmax(class_scores))
            label = labels.get(class_id, "").strip().lower()
            if not label or not any(term in label for term in VEHICLE_LABEL_TERMS):
                continue

            objectness = float(row[4])
            class_score = float(class_scores[class_id])
            confidence = objectness * class_score
            if not np.isfinite(confidence) or confidence < confidence_threshold:
                continue

            center_x = float(row[0]) * image_width
            center_y = float(row[1]) * image_height
            box_width = float(row[2]) * image_width
            box_height = float(row[3]) * image_height
            if not all(np.isfinite(value) for value in (center_x, center_y, box_width, box_height)):
                continue
            if box_width <= 0 or box_height <= 0:
                continue

            x1 = max(0, min(image_width, int(round(center_x - box_width / 2))))
            y1 = max(0, min(image_height, int(round(center_y - box_height / 2))))
            x2 = max(0, min(image_width, int(round(center_x + box_width / 2))))
            y2 = max(0, min(image_height, int(round(center_y + box_height / 2))))
            if x2 <= x1 or y2 <= y1:
                continue

            candidates.append({
                "label": label,
                "confidence": round(confidence, 4),
                "box": [x1, y1, x2, y2],
            })

    return class_aware_nms(candidates, nms_threshold)

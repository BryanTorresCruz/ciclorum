"""Local multi-view detection. Crops are transient arrays, never saved images."""
from collections import defaultdict

import cv2
import numpy as np


def intersection_over_union(box_a, box_b):
    """Return the IoU of two pixel-coordinate boxes.

    This small geometry helper remains available for the existing regression
    tests; production inference uses the Ultralytics YOLO26x result path below.
    """
    ax1, ay1, ax2, ay2 = (float(value) for value in box_a)
    bx1, by1, bx2, by2 = (float(value) for value in box_b)
    intersection = max(0.0, min(ax2, bx2) - max(ax1, bx1)) * max(0.0, min(ay2, by2) - max(ay1, by1))
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def class_aware_nms(detections, threshold=0.45):
    """Suppress overlapping boxes of the same class for regression coverage."""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("NMS threshold must be between 0 and 1.")
    by_label = defaultdict(list)
    for detection in detections:
        by_label[detection["label"]].append(detection)
    retained = []
    for candidates in by_label.values():
        pending = sorted(candidates, key=lambda item: item["confidence"], reverse=True)
        while pending:
            best = pending.pop(0)
            retained.append(best)
            pending = [
                candidate for candidate in pending
                if intersection_over_union(best["box"], candidate["box"]) <= threshold
            ]
    return sorted(retained, key=lambda item: item["confidence"], reverse=True)


def decode_yolo_detections(outputs, labels, image_width, image_height,
                           confidence_threshold=0.55, nms_threshold=0.45):
    """Decode synthetic YOLO rows used by the legacy geometry regressions.

    This compatibility helper is not used by the application. Runtime model
    inference is performed exclusively through Ultralytics YOLO26x below.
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
            if not label or not any(term in label for term in ("bicycle", "bike", "scooter")):
                continue
            confidence = float(row[4]) * float(class_scores[class_id])
            if not np.isfinite(confidence) or confidence < confidence_threshold:
                continue
            center_x, center_y = float(row[0]) * image_width, float(row[1]) * image_height
            box_width, box_height = float(row[2]) * image_width, float(row[3]) * image_height
            if not all(np.isfinite(value) for value in (center_x, center_y, box_width, box_height)):
                continue
            x1 = max(0, min(image_width, int(round(center_x - box_width / 2))))
            y1 = max(0, min(image_height, int(round(center_y - box_height / 2))))
            x2 = max(0, min(image_width, int(round(center_x + box_width / 2))))
            y2 = max(0, min(image_height, int(round(center_y + box_height / 2))))
            if box_width <= 0 or box_height <= 0 or x2 <= x1 or y2 <= y1:
                continue
            candidates.append({"label": label, "confidence": round(confidence, 4), "box": [x1, y1, x2, y2]})
    return class_aware_nms(candidates, nms_threshold)


def bicycle_class_ids(names):
    """Accept explicit e-bike labels in custom models without relabeling motorcycles."""
    supported = {'bicycle', 'bike', 'electric bicycle', 'electric bike', 'e bike', 'ebike'}
    return [index for index, name in names.items()
            if ' '.join(name.lower().replace('_', ' ').replace('-', ' ').split()) in supported]


def _overlap(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    return intersection / max(1, area_a + area_b - intersection), intersection / max(1, min(area_a, area_b))


def merge_views(views):
    """Preserve first-pass instances; conservatively associate later views.

    Contained boxes can be duplicates or occluded objects. Keep the conservative
    count and flag that ambiguity instead of claiming an extra vehicle.
    """
    merged = [dict(item) for item in views[0]] if views else []
    ambiguous = False
    for view in views[1:]:
        for item in sorted(view, key=lambda item: item['score'], reverse=True):
            matches = []
            for index, existing in enumerate(merged):
                if existing['kind'] != item['kind']:
                    continue
                iou, containment = _overlap(existing['box'], item['box'])
                if iou >= .5 or containment >= .9:
                    matches.append((iou, containment, index))
            if matches:
                iou, containment, index = max(matches)
                if containment >= .9 and iou < .5:
                    ambiguous = True
                # Keep the original geometry to avoid changing associations mid-scan.
                merged[index]['score'] = max(merged[index]['score'], item['score'])
            else:
                merged.append(dict(item))
    return merged, ambiguous


def scan_views(detector, bicycle_ids, frame, threshold, mode):
    height, width = frame.shape[:2]
    names = detector.names
    scooter_ids = [index for index, name in names.items() if name.lower().replace('_', ' ').replace('-', ' ') in {'scooter', 'electric scooter', 'e scooter', 'kick scooter'}]
    classes = list(bicycle_ids) + scooter_ids
    # Full view, mirrored view, higher detail, then four overlapping close views.
    specs = [(0, 0, width, height, 640, False), (0, 0, width, height, 640, True)]
    if mode == 'detailed':
        specs += [(0, 0, width, height, 960, False)]
        tile_w, tile_h = round(width * .75), round(height * .75)
        specs += [(x, y, tile_w, tile_h, 640, False) for y in (0, height - tile_h) for x in (0, width - tile_w)]
    views = []
    for pass_index, (x, y, w, h, size, flip) in enumerate(specs):
        crop = frame[y:y+h, x:x+w]
        image = cv2.flip(crop, 1) if flip else crop
        result = detector.predict(source=image, imgsz=size, conf=threshold if pass_index == 0 else max(.35, threshold),
            iou=.5, classes=classes, device='cpu', save=False, save_txt=False,
            save_crop=False, show=False, verbose=False)[0]
        boxes = result.boxes
        view = []
        for class_id, score, box in zip(boxes.cls.cpu().numpy().reshape(-1), boxes.conf.cpu().numpy().reshape(-1), boxes.xyxy.cpu().numpy().reshape(-1, 4)):
            if int(class_id) not in classes:
                continue
            x1, y1, x2, y2 = map(float, box)
            if flip:
                x1, x2 = w - x2, w - x1
            # Discard partial objects cut by internal tile boundaries. Full-frame
            # boundaries remain allowed so edge bikes are not always rejected.
            if (x > 0 and x1 <= w*.015) or (y > 0 and y1 <= h*.015) or (x+w < width and x2 >= w*.985) or (y+h < height and y2 >= h*.985):
                continue
            global_box = [max(0, x+x1), max(0, y+y1), min(width, x+x2), min(height, y+y2)]
            if global_box[2] <= global_box[0] or global_box[3] <= global_box[1]:
                continue
            view.append({'kind': 'bicycle' if int(class_id) in bicycle_ids else 'scooter', 'score': float(score), 'box': global_box})
        views.append(view)
    merged, ambiguous = merge_views(views)
    full_counts = [sum(item['kind'] == 'bicycle' for item in view) for view in views[:3]]
    full_counts.append(sum(item['kind'] == 'bicycle' for item in merged))
    return merged, {'passes': len(views), 'view_disagreement': len(set(full_counts)) > 1,
                    'overlap_ambiguity': ambiguous, 'scooter_supported': bool(scooter_ids)}

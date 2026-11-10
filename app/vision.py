"""Local multi-view detection. Crops are transient arrays, never saved images."""
import cv2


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

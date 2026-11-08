# Model and evaluation workflow

## Current adapter

`app/services.py` uses the local Ultralytics YOLO26x model at `data/model-artifacts/yolo26x.pt`. Install `requirements.txt`, then run `.venv\Scripts\python.exe scripts/setup_yolo.py`. A trusted local detection checkpoint can be supplied through `CICLORUM_YOLO_MODEL`. Restart the app when changing checkpoints.

The model runs on the original image in memory with aspect-ratio-preserving preprocessing at 640 pixels, confidence threshold 0.25, and IoU threshold 0.5. Bicycle/bike and explicit electric-bike classes in custom models are requested and counted; motorcycle detections are not added as bikes. Model caching and an inference lock protect concurrent use. Network/telemetry and automatic dependency installation are disabled before loading Ultralytics; inference explicitly disables saving images, crops, and text files. Only bicycle box coordinates are returned to draw a numbered overlay on the uploader's own browser preview. Shared report photos remain heavily blurred.

All counts require review. The detection score measures a candidate object, not confidence that the total is correct. Zero detections cannot establish that a rack is empty. A prototype free-space estimate is now computed as max(0, selected rack capacity - detected bicycles - supported detected scooters). The UI labels the one-vehicle/one-space assumption and requires user review before sharing. This arithmetic is not a validated rack-position occupancy model.

### Earlier YOLO11 development comparison on 2026-11-08

| Example | Manual bicycle count | Previous YOLOv4-tiny | YOLO11x at 640 |
| --- | --- | --- | --- |
| Supplied three-bike photo | 3 | 1 | 3 |
| Supplied two-bike photo | 2 | 0 | 1 |

The small electric bike heavily overlaps the conventional bike. Several tested models merged these objects or confused bicycle and motorcycle classes. Larger input sizes did not consistently improve counts. Do not lower thresholds per image, add motorcycle detections indiscriminately, or hard-code known totals. This two-bike failure motivated the subsequent YOLO26x and mirrored-standard update described below. These examples guided development and must not be presented as independent validation accuracy. Personal photos remain outside the repository.

Regression tests cover class filtering, model failures, zero detections, disabled prediction saving, detection coordinates, and blurred preview privacy. Source: [Ultralytics YOLO26](https://docs.ultralytics.com/models/yolo26/) and [prediction options](https://docs.ultralytics.com/modes/predict/). Verify model licensing before deployment.

## Split discipline

Split by `capture_session`, never by individual image. A session includes the same visit, near-identical viewpoint, and burst of photos. Freeze the split before tuning. The held-out test set must not guide model selection or threshold tuning. Keep images from each rack represented in test; with a small dataset, report per-rack counts and uncertainty rather than overclaiming generalization.

## Metrics to report

- Exact count accuracy and within-one-position accuracy on clear images (include numerator/denominator).
- Mean absolute error in available-position count.
- Error by rack, occupancy band, lighting, angle, and occlusion.
- Coverage: percentage of images for which the system returns an estimate rather than abstaining.
- Invalid/unclear image rejection rate, false confident count rate, median and p95 processing time.

For every result, compare predicted free positions to manually adjudicated ground truth. Report abstained/unclear cases separately; don't remove hard images from the report without showing their count.

## Model improvement path

1. Establish a simple, documented baseline and rack-position definition.
2. Compare object detection with rack-specific position classification or occupancy detection if bike-to-space counting fails.
3. Select an abstention threshold on validation data; test once on the frozen holdout.
4. Save model version, class list, configuration, label-guide version, data split ID, and metrics together in private project records.

## Current side-view and electric-bike scanning

Standard mode uses a full-frame and mirrored 640-pixel scan. Detailed mode combines a full 640-pixel scan, a mirrored scan, a 960-pixel scan, and four 75%-width/height crops with 50% overlap between neighbors. The first pass uses the configured confidence threshold; extra passes require at least 0.35. All crops stay in memory. Boxes are transformed into original coordinates, and detections clipped at internal crop edges are rejected. First-pass instances remain separate. Later overlapping detections (IoU >= 0.5) and contained detections (intersection/min-area >= 0.9) are associated conservatively. Containment can also hide genuinely separate overlapping bikes, so it triggers review instead of a confident extra count.

Side-view development observations (manual totals not yet confirmed):

| Photo time | Standard count | Detailed count |
| --- | --- | --- |
| 3:05:57 PM | 4 | 4 |
| 3:03:06 PM | 0 | 1 |

With YOLO26x, the earlier three-bike photo returns three and the conventional/electric two-bike photo returns two, in both Standard and Detailed modes. No image-specific thresholds, motorcycle relabeling, or hard-coded production counts are used. These four supplied photos guided development, not independent validation. Manual labels and more unseen side views are still needed to measure false additions and misses. Detailed scans took about four seconds after model warmup on this machine.

The default COCO checkpoint has no dedicated electric-scooter class. Return null for scooter counts when unsupported. Custom checkpoints may expose scooter, electric_scooter, e-scooter, or kick scooter labels; count those separately and never convert motorcycle labels to scooters. The UI explicitly shows the unsupported state.


### Repeating the local photo regressions

Set `CICLORUM_TEST_PHOTO_DIR` to your local rack photo directory, then run `python -m unittest discover -s tests -v`. The optional tests check the supplied two- and three-bike photos in both scan modes; without that variable, personal-photo checks are skipped and synthetic unit tests still run. No original photo fixtures are committed. These examples were used to select the model and are development regressions, not proof of accuracy on unseen racks.

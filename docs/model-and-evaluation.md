# Model and evaluation workflow

## Current adapter

`app/services.py` loads local Darknet-format YOLO configuration and weights through OpenCV DNN. The required class-name file is supplied through `CICLORUM_MODEL_NAMES`. The decoder in `app/vision.py`:

- filters detections to labels containing `bicycle`, `bike`, or `scooter`;
- calculates each detection score as objectness multiplied by its highest class score;
- applies class-aware non-maximum suppression so overlapping boxes for the same class do not count as separate objects;
- clips bounding boxes to the image dimensions.

The browser exposes this as an experimental action separate from a rider-entered community report. Missing model files return a service-unavailable response. If no bicycle/scooter is detected, the adapter returns `status: uncertain` and no available-space count. It does not interpret zero detections as proof that the rack is empty.

A positive result remains a baseline estimate: detected bicycles/scooters are subtracted from configured rack capacity. One detected vehicle is not always one occupied rack position. Multiple bicycles can share a rail, a bicycle may be partly hidden, and detections may be missed. Validate the counting rule per rack before presenting a result as useful to riders.

Configure local environment variables:

```powershell
$env:CICLORUM_MODEL_CONFIG = "C:\path\to\model.cfg"
$env:CICLORUM_MODEL_WEIGHTS = "C:\path\to\model.weights"
$env:CICLORUM_MODEL_NAMES = "C:\path\to\classes.names"
$env:CICLORUM_CONFIDENCE_THRESHOLD = "0.55"
$env:CICLORUM_NMS_THRESHOLD = "0.45"
```

Model files and private photos are gitignored. Verify the source and license for any pretrained weights before use or redistribution.

## Split discipline

Split by `capture_session`, never by individual image. A session includes the same visit, near-identical viewpoint, and burst of photos. Freeze the split before tuning. The held-out test set must not guide model selection or threshold tuning. Keep images from each rack represented in test; with a small dataset, report per-rack counts and uncertainty rather than overclaiming generalization.

## Metrics to report

- Exact count accuracy and within-one-position accuracy on clear images (include numerator/denominator).
- Mean absolute error in available-position count.
- Error by rack, occupancy band, lighting, angle, and occlusion.
- Coverage: percentage of images for which the system returns an estimate rather than abstaining.
- Invalid/unclear image rejection rate, false confident count rate, median and p95 processing time.
- Duplicate-detection rate before and after NMS, using manually reviewed examples.

For every result, compare predicted free positions to manually adjudicated ground truth. Report abstained/unclear cases separately; do not remove hard images from the report without showing their count. The returned mean detection score is not a calibrated probability that the final free-space count is correct.

## Model improvement path

1. Establish a simple, documented baseline and rack-position definition.
2. Compare object detection with rack-specific position classification or occupancy detection if bike-to-space counting fails.
3. Select an abstention threshold on validation data; test once on the frozen holdout.
4. Save model version, class list, configuration, label-guide version, data split ID, and metrics together in private project records.
5. Benchmark model loading plus inference and separately measure the full browser-to-result response time.

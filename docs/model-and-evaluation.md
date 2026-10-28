# Model and evaluation workflow

## Current adapter

`app/services.py` loads local Darknet-format YOLO configuration and weights through OpenCV DNN. It filters classes named bicycle/bike/scooter and subtracts detections from the configured rack capacity. This is an integration baseline only: one detected bike is not always one occupied rack position. Validate the counting rule for each rack before presenting any number as useful to riders. Missing weights yield a service-unavailable message, never a fabricated estimate.

Configure local environment variables:

```powershell
$env:CICLORUM_MODEL_CONFIG = "C:\path\to\model.cfg"
$env:CICLORUM_MODEL_WEIGHTS = "C:\path\to\model.weights"
$env:CICLORUM_MODEL_NAMES = "C:\path\to\classes.names"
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

For every result, compare predicted free positions to manually adjudicated ground truth. Report abstained/unclear cases separately; don't remove hard images from the report without showing their count.

## Model improvement path

1. Establish a simple, documented baseline and rack-position definition.
2. Compare object detection with rack-specific position classification or occupancy detection if bike-to-space counting fails.
3. Select an abstention threshold on validation data; test once on the frozen holdout.
4. Save model version, class list, configuration, label-guide version, data split ID, and metrics together in private project records.

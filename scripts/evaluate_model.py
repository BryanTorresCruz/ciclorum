r"""Evaluate the bicycle counter on the frozen, session-split dataset.

Runs the same pipeline the web app uses (image checks -> multi-view YOLO scan ->
availability estimate) on every image of the chosen split(s) and compares the
estimated free positions with the adjudicated labels. Results contain image IDs
and numbers only; no image is copied or uploaded anywhere.

Example:
    python scripts/evaluate_model.py data/labels/manifest.csv /private/images \
        --splits split_manifest.csv --scan-mode both --clear lighting=even

Error is predicted free positions minus labeled free positions, so a negative
error means the model counted more bicycles than the label says.
"""

import argparse
import csv
import io
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import services  # noqa: E402
from app.vision import scan_views  # noqa: E402
from prepare_dataset import load_rows  # noqa: E402

TOLERANCE = 1                  # "within one position"
R6_TARGET = 0.85               # requirement R6: >=85% within one position on clear held-out images
R7_SECONDS = 10.0              # requirement R7: ~10 s analysis time
BREAKDOWNS = ("rack_id", "lighting", "camera_angle", "occupancy_band")
FIELDS = [
    "image_id", "rack_id", "split", "capture_session", "lighting", "camera_angle", "occupancy_band",
    "capacity", "true_available", "predicted_available", "error", "abs_error", "exact", "within_1",
    "detected_bicycles", "over_capacity", "view_disagreement", "overlap_ambiguity", "flagged",
    "rejected", "reject_reason", "seconds", "scan_mode",
]


class FileUpload:
    """Minimal stand-in for a Werkzeug upload so the app's own image checks run unchanged."""

    def __init__(self, path: Path):
        self.filename = path.name
        self.stream = io.BytesIO(path.read_bytes())


def wilson_interval(successes, total, z=1.96):
    """95% Wilson score interval; behaves sensibly with the small samples this dataset will have."""
    if total == 0:
        return None, None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def parse_clear_filters(values, columns):
    """--clear key=a,b (repeat the flag for more keys): AND across keys, OR across values."""
    filters = {}
    for item in values or []:
        key, _, raw = item.partition("=")
        key = key.strip()
        allowed = {part.strip().lower() for part in raw.split(",") if part.strip()}
        if key not in columns or not allowed:
            raise ValueError(f"--clear must look like column=value[,value]; got '{item}'. Columns: {', '.join(sorted(columns))}")
        filters[key] = allowed
    return filters


def is_clear(row, filters):
    return all((row.get(key) or "").strip().lower() in allowed for key, allowed in filters.items())


def read_splits(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not {"image_id", "split"} <= set(reader.fieldnames or []):
            raise ValueError("The split manifest needs image_id and split columns (output of prepare_dataset.py).")
        return {row["image_id"].strip(): row["split"].strip().lower() for row in reader}


def evaluate_image(row, split, image_root, detector, bicycle_ids, threshold, mode):
    """Run the app's own checks and scan on one labeled image and score the estimate."""
    capacity = int(row["capacity"])
    true_available = int(row["available_positions"])
    record = {
        "image_id": row["image_id"].strip(), "rack_id": row["rack_id"].strip(), "split": split,
        "capture_session": row["capture_session"].strip(),
        "lighting": row.get("lighting", "").strip(), "camera_angle": row.get("camera_angle", "").strip(),
        "occupancy_band": row.get("occupancy_band", "").strip(),
        "capacity": capacity, "true_available": true_available, "scan_mode": mode,
        "rejected": False, "reject_reason": "",
    }
    started = time.perf_counter()
    try:
        frame, _raw = services._read_and_check_image(FileUpload(image_root / record["image_id"]))
    except ValueError as exc:
        record.update(rejected=True, reject_reason=str(exc), seconds=round(time.perf_counter() - started, 3))
        return record
    candidates, info = scan_views(detector, bicycle_ids, frame, threshold, mode)
    bicycles = sum(item["kind"] == "bicycle" for item in candidates)
    scooters = sum(item["kind"] == "scooter" for item in candidates) if info["scooter_supported"] else None
    estimate = services.estimate_rack_availability({"capacity": capacity}, bicycles, scooters)
    predicted = estimate["estimated_available_spaces"]
    error = predicted - true_available
    flagged = bool(estimate["over_capacity"] or info["view_disagreement"] or info["overlap_ambiguity"])
    record.update(
        predicted_available=predicted, error=error, abs_error=abs(error), exact=error == 0,
        within_1=abs(error) <= TOLERANCE, detected_bicycles=bicycles, over_capacity=estimate["over_capacity"],
        view_disagreement=info["view_disagreement"], overlap_ambiguity=info["overlap_ambiguity"],
        flagged=flagged, seconds=round(time.perf_counter() - started, 3),
    )
    return record


def accuracy_block(records):
    n = len(records)
    block = {"n": n}
    if n == 0:
        return block
    for name in ("exact", "within_1"):
        k = sum(bool(r[name]) for r in records)
        low, high = wilson_interval(k, n)
        block[name] = {"k": k, "n": n, "rate": round(k / n, 4), "ci95": [round(low, 4), round(high, 4)]}
    errors = np.array([r["error"] for r in records], dtype=float)
    block["mae"] = round(float(np.abs(errors).mean()), 3)
    block["mean_signed_error"] = round(float(errors.mean()), 3)
    return block


def _group_stats(records):
    n = len(records)
    return {
        "n": n,
        "exact": round(sum(bool(r["exact"]) for r in records) / n, 3),
        "within_1": round(sum(bool(r["within_1"]) for r in records) / n, 3),
        "mae": round(float(np.mean([r["abs_error"] for r in records])), 3),
    }


def summarize(records, run_info, clear_filters):
    accepted = [r for r in records if not r["rejected"]]
    rejected = [r for r in records if r["rejected"]]
    unflagged = [r for r in accepted if not r["flagged"]]
    false_confident = [r for r in unflagged if r["abs_error"] > TOLERANCE]
    times = [r["seconds"] for r in accepted]
    summary = {
        "run": run_info,
        "images": {
            "in_split": len(records), "processed": len(accepted),
            "rejected_by_quality_checks": len(rejected),
            "rejection_rate": round(len(rejected) / len(records), 4) if records else None,
            "reject_reasons": dict(Counter(r["reject_reason"] for r in rejected)),
        },
        "all_processed": accuracy_block(accepted),
        "warnings": {
            "flagged_for_review": len(accepted) - len(unflagged),
            "unflagged": len(unflagged),
            "false_confident": {  # wrong by more than the tolerance although the app showed no warning
                "k": len(false_confident), "n": len(unflagged),
                "rate": round(len(false_confident) / len(unflagged), 4) if unflagged else None,
            },
        },
    }
    if times:
        summary["timing_seconds"] = {
            "n": len(times), "median": round(float(np.median(times)), 2),
            "p95": round(float(np.percentile(times, 95)), 2), "max": round(max(times), 2),
        }
    headline = accepted
    if clear_filters:
        clear = [r for r in accepted if is_clear(r, clear_filters)]
        summary["clear_subset"] = {"definition": {k: sorted(v) for k, v in clear_filters.items()}, **accuracy_block(clear)}
        headline = clear
    breakdown = {}
    for dimension in BREAKDOWNS:
        groups = defaultdict(list)
        for record in accepted:
            groups[record[dimension] or "(blank)"].append(record)
        breakdown[dimension] = {key: _group_stats(items) for key, items in sorted(groups.items())}
    summary["breakdown"] = breakdown
    targets = {"R6_target_within_1": R6_TARGET, "R7_target_seconds": R7_SECONDS}
    if headline:
        block = accuracy_block(headline)
        targets["R6_evaluated_on"] = "clear subset" if clear_filters else "all processed images"
        targets["R6_within_1_rate"] = block["within_1"]["rate"]
        targets["R6_point_estimate_meets_target"] = block["within_1"]["rate"] >= R6_TARGET
        targets["R6_ci95_lower_meets_target"] = block["within_1"]["ci95"][0] >= R6_TARGET
    if times:
        targets["R7_p95_seconds"] = summary["timing_seconds"]["p95"]
        targets["R7_p95_within_target"] = summary["timing_seconds"]["p95"] <= R7_SECONDS
    summary["targets"] = targets
    return summary


def format_report(summary):
    run, images, warnings = summary["run"], summary["images"], summary["warnings"]
    lines = [
        f"=== {run['model']} | scan mode: {run['scan_mode']} | threshold {run['threshold']} | splits: {', '.join(run['splits'])} ===",
        f"Images: {images['in_split']} in split, {images['processed']} processed, "
        f"{images['rejected_by_quality_checks']} rejected by quality checks",
    ]
    for reason, count in images["reject_reasons"].items():
        lines.append(f"   rejected x{count}: {reason}")

    def show(title, block):
        if block.get("n"):
            lines.append(
                f"{title} (n={block['n']}): exact {block['exact']['k']}/{block['n']} = {block['exact']['rate']:.1%} "
                f"[95% CI {block['exact']['ci95'][0]:.1%}-{block['exact']['ci95'][1]:.1%}] | "
                f"within one {block['within_1']['k']}/{block['n']} = {block['within_1']['rate']:.1%} "
                f"[95% CI {block['within_1']['ci95'][0]:.1%}-{block['within_1']['ci95'][1]:.1%}] | "
                f"MAE {block['mae']} | mean error {block['mean_signed_error']:+}"
            )

    show("All processed", summary["all_processed"])
    if "clear_subset" in summary:
        show("Clear subset", summary["clear_subset"])
    fc = warnings["false_confident"]
    lines.append(
        f"Flagged for review: {warnings['flagged_for_review']} | wrong without a warning: {fc['k']}/{fc['n']}"
    )
    if "timing_seconds" in summary:
        t = summary["timing_seconds"]
        lines.append(f"Time per image: median {t['median']} s, p95 {t['p95']} s, max {t['max']} s (n={t['n']}, warm model)")
    targets = summary["targets"]
    if "R6_within_1_rate" in targets:
        lines.append(
            f"R6 (>= {R6_TARGET:.0%} within one, {targets['R6_evaluated_on']}): {targets['R6_within_1_rate']:.1%} -> "
            f"point estimate {'meets' if targets['R6_point_estimate_meets_target'] else 'MISSES'} the target; "
            f"CI lower bound {'meets' if targets['R6_ci95_lower_meets_target'] else 'does not meet'} it"
        )
    if "R7_p95_seconds" in targets:
        lines.append(f"R7 (~{R7_SECONDS:.0f} s): p95 {targets['R7_p95_seconds']} s -> "
                     f"{'within' if targets['R7_p95_within_target'] else 'ABOVE'} the target")
    for dimension, groups in summary["breakdown"].items():
        lines.append(f"By {dimension}:")
        for key, stats in groups.items():
            lines.append(f"   {key}: n={stats['n']}, exact {stats['exact']:.0%}, within one {stats['within_1']:.0%}, MAE {stats['mae']}")
    return "\n".join(lines)


def _environment():
    from importlib import metadata

    versions = {}
    for package in ("ultralytics", "torch", "opencv-python", "opencv-python-headless", "numpy"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            pass
    return versions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path, help="Labeled CSV (same one given to prepare_dataset.py)")
    parser.add_argument("image_root", type=Path, help="Private local directory with the image files")
    parser.add_argument("--splits", type=Path, default=Path("split_manifest.csv"), help="Frozen split manifest from prepare_dataset.py")
    parser.add_argument("--split", action="append", choices=["train", "validation", "test"], help="Split(s) to evaluate (default: test)")
    parser.add_argument("--scan-mode", choices=["standard", "detailed", "both"], default="detailed")
    parser.add_argument("--model", help="Path to a .pt model (default: CICLORUM_YOLO_MODEL or the app default)")
    parser.add_argument("--threshold", type=float, default=float(os.getenv("CICLORUM_CONFIDENCE_THRESHOLD", "0.25")))
    parser.add_argument("--clear", action="append", metavar="COLUMN=VALUE[,VALUE]",
                        help="Define the 'clear, properly framed' subset for R6; repeat for several columns")
    parser.add_argument("--limit", type=int, help="Evaluate only the first N images (quick smoke test)")
    parser.add_argument("--output-dir", type=Path, default=Path("evaluation_results"))
    args = parser.parse_args(argv)
    splits_wanted = args.split or ["test"]

    try:
        if not 0 < args.threshold < 1:
            raise ValueError("--threshold must be between 0 and 1.")
        rows = load_rows(args.manifest, args.image_root)
        filters = parse_clear_filters(args.clear, set(rows[0]))
        split_of = read_splits(args.splits)
    except (OSError, ValueError) as exc:
        print(f"Evaluation stopped: {exc}", file=sys.stderr)
        return 2
    selected = [(row, split_of[row["image_id"].strip()]) for row in rows
                if split_of.get(row["image_id"].strip()) in splits_wanted]
    if args.limit:
        selected = selected[: args.limit]
    if not selected:
        print(f"Evaluation stopped: no images in split(s) {', '.join(splits_wanted)}.", file=sys.stderr)
        return 2
    if "test" in splits_wanted:
        print("Reminder: the test split is for the final report. Do not use these results to tune thresholds or pick models.")

    if args.model:
        os.environ["CICLORUM_YOLO_MODEL"] = args.model
    try:
        model_path = services._model_paths()[0]
        load_started = time.perf_counter()
        detector, bicycle_ids = services._load_bicycle_detector(model_path)
        scan_views(detector, bicycle_ids, np.full((480, 640, 3), 128, np.uint8), args.threshold, "standard")  # warm-up
        load_seconds = round(time.perf_counter() - load_started, 2)
    except RuntimeError as exc:
        print(f"Evaluation stopped: {exc}", file=sys.stderr)
        return 2

    modes = ["standard", "detailed"] if args.scan_mode == "both" else [args.scan_mode]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(model_path).stem
    for mode in modes:
        records = []
        for index, (row, split) in enumerate(selected, start=1):
            records.append(evaluate_image(row, split, args.image_root, detector, bicycle_ids, args.threshold, mode))
            if index % 10 == 0:
                print(f"  [{mode}] {index}/{len(selected)}", file=sys.stderr)
        run_info = {
            "model": stem, "scan_mode": mode, "threshold": args.threshold, "splits": splits_wanted,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "model_load_and_warmup_seconds": load_seconds, "device": "cpu", "environment": _environment(),
        }
        summary = summarize(records, run_info, filters)
        with (args.output_dir / f"per_image_{stem}_{mode}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore", restval="")
            writer.writeheader()
            writer.writerows(records)
        (args.output_dir / f"summary_{stem}_{mode}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(format_report(summary))
        print()
    print(f"Wrote results to {args.output_dir} (private: keep it out of Git).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Validate the image manifest and make leakage-safe capture-session splits."""

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = {
    "image_id", "rack_id", "capture_session", "lighting", "camera_angle",
    "capacity", "occupied_positions", "available_positions", "privacy_review", "label_status",
}
VALID_PRIVACY = {"clear", "cropped", "discard"}
VALID_LABELS = {"reviewed", "needs_review", "excluded"}


def load_rows(manifest: Path, image_root: Path):
    with manifest.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {', '.join(sorted(missing))}")
        rows = list(reader)
    if not rows:
        raise ValueError("Manifest has no image records.")

    ids = set()
    for line, row in enumerate(rows, start=2):
        image_id = row["image_id"].strip()
        if not image_id or image_id in ids:
            raise ValueError(f"Line {line}: image_id is empty or duplicated.")
        ids.add(image_id)
        if Path(image_id).name != image_id:
            raise ValueError(f"Line {line}: image_id must be a filename, not a path.")
        image_path = image_root / image_id
        if not image_path.is_file():
            raise ValueError(f"Line {line}: missing local image {image_path}")
        if row["privacy_review"].strip().lower() not in VALID_PRIVACY:
            raise ValueError(f"Line {line}: privacy_review must be clear, cropped, or discard.")
        if row["label_status"].strip().lower() not in VALID_LABELS:
            raise ValueError(f"Line {line}: label_status must be reviewed, needs_review, or excluded.")
        try:
            capacity = int(row["capacity"])
            occupied = int(row["occupied_positions"])
            available = int(row["available_positions"])
        except (TypeError, ValueError):
            raise ValueError(f"Line {line}: capacity and position counts must be integers.")
        if capacity <= 0 or min(occupied, available) < 0 or occupied + available != capacity:
            raise ValueError(f"Line {line}: occupied + available must equal positive capacity.")
        if not row["rack_id"].strip() or not row["capture_session"].strip():
            raise ValueError(f"Line {line}: rack_id and capture_session are required.")
    return rows


def make_splits(rows, seed: int, ratios=(0.70, 0.15, 0.15)):
    groups = defaultdict(list)
    for row in rows:
        if row["label_status"].strip().lower() == "reviewed" and row["privacy_review"].strip().lower() in {"clear", "cropped"}:
            groups[row["capture_session"].strip()].append(row)
    keys = list(groups)
    if len(keys) < 3:
        raise ValueError("At least three reviewed capture sessions are required for separate train/validation/test splits.")
    random.Random(seed).shuffle(keys)
    train_end = max(1, round(len(keys) * ratios[0]))
    valid_end = max(train_end + 1, round(len(keys) * (ratios[0] + ratios[1])))
    valid_end = min(valid_end, len(keys) - 1)
    assignment = {key: "train" for key in keys[:train_end]}
    assignment.update({key: "validation" for key in keys[train_end:valid_end]})
    assignment.update({key: "test" for key in keys[valid_end:]})
    output = []
    for row in rows:
        session = row["capture_session"].strip()
        eligible = (
            row["label_status"].strip().lower() == "reviewed"
            and row["privacy_review"].strip().lower() in {"clear", "cropped"}
        )
        split = assignment.get(session, "excluded") if eligible else "excluded"
        output.append({"image_id": row["image_id"], "rack_id": row["rack_id"], "capture_session": session, "split": split})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="CSV based on data/labels/template.csv")
    parser.add_argument("image_root", type=Path, help="Private local directory containing image_id files")
    parser.add_argument("--output", type=Path, default=Path("split_manifest.csv"))
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    try:
        rows = load_rows(args.manifest, args.image_root)
        split_rows = make_splits(rows, args.seed)
    except (OSError, ValueError) as exc:
        print(f"Dataset preparation stopped: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["image_id", "rack_id", "capture_session", "split"])
        writer.writeheader()
        writer.writerows(split_rows)
    print("Image split counts:", dict(Counter(row["split"] for row in split_rows)))
    print(f"Capture sessions kept together: {len({row['capture_session'] for row in split_rows if row['split'] != 'excluded'})}")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

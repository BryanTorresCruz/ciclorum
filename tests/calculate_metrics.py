import csv
from pathlib import Path

csv_path = Path(__file__).parent / "ciclorum_test_results_final.csv"

rows = []
with open(csv_path, newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        try:
            yolo = int(row["yolo_count"])
            gt = int(row["ground_truth"])
            rows.append((yolo, gt))
        except (ValueError, KeyError):
            continue

if not rows:
    print("No valid rows found.")
    exit()

errors = [abs(yolo - gt) for yolo, gt in rows]
exact = sum(1 for e in errors if e == 0)
within1 = sum(1 for e in errors if e <= 1)
mae = sum(errors) / len(errors)
max_err = max(errors)

print(f"Images evaluated: {len(rows)}")
print(f"Exact match:      {exact}/{len(rows)} ({exact/len(rows)*100:.1f}%)")
print(f"Within ±1:        {within1}/{len(rows)} ({within1/len(rows)*100:.1f}%)")
print(f"MAE:              {mae:.2f}")
print(f"Max error:        {max_err}")

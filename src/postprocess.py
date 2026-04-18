"""Postprocessing steps for candidates_raw.csv."""

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "candidates_raw.csv"


def add_simulated_reliability(seed: int = 42) -> None:
    """Add a 'reliability' column: simulated count of past deals (0–10).

    Distribution: 50% of candidates get 0, the rest are uniform in 1–10.
    """
    rows = []
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for row in reader:
            rows.append(row)

    if "reliability" not in fieldnames:
        fieldnames.append("reliability")

    rng = random.Random(seed)
    for row in rows:
        if rng.random() < 0.5:
            row["reliability"] = 0
        else:
            row["reliability"] = rng.randint(1, 10)

    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Added reliability column to {CSV_PATH} ({len(rows)} rows)")


if __name__ == "__main__":
    add_simulated_reliability()

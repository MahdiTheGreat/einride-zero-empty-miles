"""Postprocessing steps for candidates_raw.csv."""

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "candidates_raw.csv"


def add_simulated_closed_deals(seed: int = 42) -> None:
    """Add a 'closed_deals' column: simulated count of past deals (0–10).

    Distribution: 50% of candidates get 0, the rest are uniform in 1–10.
    """
    rows = []
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for row in reader:
            rows.append(row)

    if "closed_deals" not in fieldnames:
        fieldnames.append("closed_deals")

    rng = random.Random(seed)
    for row in rows:
        if rng.random() < 0.5:
            row["closed_deals"] = 0
        else:
            row["closed_deals"] = rng.randint(1, 10)

    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Added closed_deals column to {CSV_PATH} ({len(rows)} rows)")


if __name__ == "__main__":
    add_simulated_closed_deals()

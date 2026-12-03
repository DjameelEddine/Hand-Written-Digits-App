"""Print how many drawings are stored, and how many are flagged."""

import json
from collections import Counter
from pathlib import Path

METADATA = Path(__file__).resolve().parent / "dataset" / "metadata.jsonl"


def main():
    if not METADATA.exists():
        print("No samples yet.")
        return

    saved = Counter()
    flagged = Counter()
    with METADATA.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            saved[row["label"]] += 1
            if row["flagged"]:
                flagged[row["label"]] += 1

    total = sum(saved.values())
    flagged_total = sum(flagged.values())
    print(f"Samples: {total}")
    print(f"Flagged: {flagged_total}")
    print(f"{'Digit':>5}  {'Saved':>5}  {'Flagged':>7}")
    for digit in range(10):
        print(f"{digit:>5}  {saved[digit]:>5}  {flagged[digit]:>7}")


if __name__ == "__main__":
    main()

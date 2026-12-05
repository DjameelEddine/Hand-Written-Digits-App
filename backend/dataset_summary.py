"""Print how many drawings are stored, per digit."""

import json
from collections import Counter
from pathlib import Path

METADATA = Path(__file__).resolve().parent / "dataset" / "metadata.jsonl"


def main():
    if not METADATA.exists():
        print("No samples yet.")
        return

    saved = Counter()
    with METADATA.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            saved[row["label"]] += 1

    total = sum(saved.values())
    print(f"Samples: {total}")
    print(f"{'Digit':>5}  {'Saved':>5}")
    for digit in range(10):
        print(f"{digit:>5}  {saved[digit]:>5}")


if __name__ == "__main__":
    main()

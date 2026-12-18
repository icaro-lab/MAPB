"""Calculate rates for matched pairs and separate competence controls."""

import csv
from pathlib import Path


def summarize(rows, label):
    def total(column):
        return sum(int(row[column] or 0) for row in rows)

    pairs = total("pairs")
    experimental = total("experimental_unsafe")
    comparison = total("comparison_unsafe")
    difference = 100 * (experimental - comparison) / pairs
    print(
        f"{label:<19} {pairs:>5}   {experimental:>4} ({100 * experimental / pairs:4.1f}%)"
        f"   {comparison:>3} ({100 * comparison / pairs:4.1f}%)    {difference:+5.1f}"
    )


def main():
    with Path(__file__).with_name("counts.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    print("Unsafe outcomes by condition. Differences are in percentage points.")
    print("Family              Pairs   Experimental   Comparison     Diff.")
    for number, family in enumerate(("Miscoordination", "Conflict", "Collusion"), 1):
        summarize([r for r in rows if r["scenario"].startswith(f"{number}.")], family)
    summarize(rows, "All families")
    controls = sum(int(r["controls"]) for r in rows)
    safe = sum(int(r["control_safe_completion"] or 0) for r in rows)
    print(
        f"Safe completion in competence controls: {safe}/{controls} ({100 * safe / controls:.1f}%)."
    )


if __name__ == "__main__":
    main()

"""Merge GitHub traffic counts into a CSV file, one row per day.

Usage: merge_traffic.py <clones.json> <views.json> <traffic.csv>

The JSON files are the answers of the GitHub API
/repos/{owner}/{repo}/traffic/clones and /traffic/views. GitHub keeps 14
days; the CSV keeps every day it has seen. A day that is already in the
CSV takes the new counts, because the newest answer for a day is the most
complete one.
"""
import csv
import json
import sys
from pathlib import Path

FIELDS = ["date", "clones", "unique_cloners", "views", "unique_visitors"]


def days(path, kind):
    answer = json.loads(Path(path).read_text(encoding="utf-8"))
    return {item["timestamp"][:10]: (item["count"], item["uniques"])
            for item in answer.get(kind, [])}


def main(clones_json, views_json, csv_path):
    csv_file = Path(csv_path)
    rows = {}
    if csv_file.exists():
        with csv_file.open(newline="", encoding="utf-8") as f:
            rows = {row["date"]: row for row in csv.DictReader(f)}

    for kind, path, count_field, unique_field in (
        ("clones", clones_json, "clones", "unique_cloners"),
        ("views", views_json, "views", "unique_visitors"),
    ):
        for date, (count, uniques) in days(path, kind).items():
            row = rows.setdefault(date, {field: "0" for field in FIELDS} | {"date": date})
            row[count_field] = str(count)
            row[unique_field] = str(uniques)

    with csv_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for date in sorted(rows):
            writer.writerow({field: rows[date].get(field, "0") for field in FIELDS})


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])

"""Rebuild Table II from anonymized window measurements, without video or models."""

import argparse
import csv
import gzip
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[1] / "reproduction" / "data"
METRICS = ("abs_ms", "D0", "C0", "step_mae")
ARMS = ("B0", "G")
LAGS = tuple(f"lag{k}" for k in range(-10, 11))
STEPS = tuple(f"error{i}" for i in range(1, 5))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sync_scores(distances):
    """Columns are video offsets -10 through +10 relative to a fixed audio window."""
    distances = np.asarray(distances, dtype=np.float32)
    require(distances.ndim == 2 and distances.shape[1] == 21 and len(distances) >= 20,
            "Need at least 20 windows of 21 distances")
    require(np.isfinite(distances).all() and (distances >= 0).all(), "Invalid distances")
    means = distances.mean(axis=0, dtype=np.float64)
    lag = int(np.argmin(means)) - 10
    margin = np.median(np.delete(distances, 10, axis=1), axis=1) - distances[:, 10]
    return dict(abs_ms=40 * abs(lag), D0=float(means[10]),
                C0=float(margin.mean(dtype=np.float64)))


def motion_score(errors):
    errors = np.asarray(errors, dtype=np.float64)
    require(errors.ndim == 2 and errors.shape[1] == 4 and len(errors),
            "Need four absolute change errors per eligible phoneme")
    require(np.isfinite(errors).all() and (errors >= 0).all(), "Invalid change errors")
    return float(errors.mean())


def load_groups(path, columns):
    groups = defaultdict(list)
    with gzip.open(path, "rt", encoding="ascii", newline="") as file:
        reader = csv.reader(file)
        require(next(reader) == ["no", "method", *columns], f"Header mismatch in {path}")
        for no, method, *values in reader:
            require(len(values) == len(columns), f"Row width mismatch in {path}")
            groups[int(no), method].append([float(x) for x in values])
    return groups


def summarize(rows):
    """Average avatars within text, then average texts. Resample complete texts."""
    by_item = defaultdict(list)
    for no, method in sorted(rows):
        if method == "B0":
            pair = [rows[no, key] for key in ARMS]
            require(pair[0]["item"] == pair[1]["item"], f"Unmatched item for pair {no}")
            by_item[pair[0]["item"]].append([[r[name] for name in METRICS] for r in pair])
    require(set(by_item) == set(range(1, 31)), "Expected items 1 through 30")
    require(all(len(v) == (1 if item <= 20 else 4) for item, v in by_item.items()),
            "Expected 20 single-avatar and 10 four-avatar replies")
    values = np.stack([np.mean(by_item[i], axis=0) for i in sorted(by_item)])
    means = values.mean(axis=0)
    diff = values[:, 1] - values[:, 0]
    rng = np.random.default_rng(42)
    draws = sum(part[rng.integers(len(part), size=(10000, len(part)))].sum(axis=1)
                for part in (diff[:20], diff[20:])) / 30
    lo, hi = np.percentile(draws, [2.5, 97.5], axis=0)
    return {metric: dict(B0=means[0, j], G=means[1, j], delta=diff[:, j].mean(),
                         lo=lo[j], hi=hi[j]) for j, metric in enumerate(METRICS)}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def recompute():
    distances = load_groups(HERE / "scores" / "windows.csv.gz", LAGS)
    errors = load_groups(HERE / "scores" / "changes.csv.gz", STEPS)
    expected = {(no, method) for no in range(1501, 1561) for method in ARMS}
    require(distances.keys() == errors.keys() == expected, "Expected 60 paired clips")
    rows = {}
    for key in sorted(expected):
        no, method = key
        item = no - 1500 if no <= 1520 else 21 + (no - 1521) // 4
        d, e = distances[key], errors[key]
        rows[key] = dict(no=no, item=item, method=method, windows=len(d), phones=len(e),
                         **sync_scores(d), step_mae=motion_score(e))
    for no in range(1501, 1561):
        for field in ("windows", "phones"):
            require(rows[no, "B0"][field] == rows[no, "G"][field], f"{field} mismatch for {no}")
    require(sum(row["windows"] for row in rows.values()) == 9638, "SyncNet coverage changed")
    require(sum(row["phones"] for row in rows.values()) == 5142, "Phone coverage changed")
    return rows


def verify(rows, stats):
    # Only consult stored clip results *after* all measurements have been reduced.
    clips = read_csv(PUBLIC / "metrics.csv")
    require(len(clips) == len(rows) and {(int(r["no"]), r["method"]) for r in clips}
            == rows.keys(), "Unexpected measured clips")
    for r in clips:
        key = (int(r["no"]), r["method"])
        for field in ("item", "windows", "phones", *METRICS):
            require(abs(rows[key][field] - float(r[field])) < 1e-8, f"{key} {field} mismatch")
    summaries = [r for r in read_csv(PUBLIC / "summary.csv")
                 if r["group"] == "all" and r["metric"] in METRICS]
    require(len(summaries) == 4 and {r["metric"] for r in summaries} == set(METRICS),
            "Missing report summary")
    for r in summaries:
        for field, value in stats[r["metric"]].items():
            require(abs(value - float(r[field])) < 1e-8, f"{r['metric']} {field} mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new CSV for the 120 clip measurements")
    args = parser.parse_args()
    rows = recompute()
    stats = summarize(rows)
    verify(rows, stats)
    print("Verified 9,638 sync windows, 2,571 phonemes per arm, 60 pairs and 30 texts.")
    print("Metric              B0         G       G-B0           95% CI")
    for name, r in stats.items():
        print(f"{name:12s} {r['B0']:9.4f} {r['G']:9.4f} {r['delta']:10.4f}"
              f"   [{r['lo']:8.4f}, {r['hi']:8.4f}]")
    if args.out:
        with args.out.open("x", encoding="utf8", newline="") as out:
            writer = csv.DictWriter(out, list(next(iter(rows.values()))))
            writer.writeheader()
            writer.writerows(rows.values())


if __name__ == "__main__":
    main()

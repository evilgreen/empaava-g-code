"""Recompute rendering and quality summaries from CSVs. No renderer is required."""

import csv
import math
from itertools import product
from pathlib import Path
from statistics import mean, median, quantiles, stdev

DATA = Path(__file__).resolve().parents[2] / "experiments" / "resolution_optimization" / "results"
SIZES = {"R100": (550, 802), "R80": (440, 642), "R60": (330, 482), "R40": (220, 320)}
RUNS, FRAMES = range(1, 6), range(44)


def indexed(name, *indices):
    records = {}
    with (DATA / ("quality" if name.startswith("quality") else "rendering") / name).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["group"], *(int(row[k]) for k in indices))
            if key in records:
                raise ValueError(f"Duplicate {name} record {key}")
            records[key] = row
    return records


def check(row, field, expected):
    if not math.isclose(float(row[field]), expected, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(f"{row['group']} {field} is {row[field]}, expected {expected}")


def main():
    runs = indexed("metrics.csv", "repeat")
    timings = indexed("frame_times.csv", "repeat", "frame")
    scores = indexed("quality_per_frame.csv", "frame")
    quality = indexed("quality_summary.csv")
    lower = set(SIZES) - {"R100"}
    for table, keys in [(runs, product(SIZES, RUNS)), (timings, product(SIZES, RUNS, FRAMES)),
                        (scores, product(lower, FRAMES)), (quality, product(lower))]:
        if table.keys() != set(keys):
            raise ValueError("Unexpected group, repeat or frame coverage")

    baseline = mean(float(runs["R100", r]["total_s"]) for r in RUNS)
    print("Group   Mean s   Saved s   Saved %   Mean FPS   FPS range        SSIM     PSNR dB")
    for group, (width, height) in SIZES.items():
        totals, rates = [], []
        for r in RUNS:
            row = runs[group, r]
            elapsed = float(row["total_s"])
            ms = [float(timings[group, r, i]["latency_ms"]) for i in FRAMES]
            # The full sequence timer includes loop overhead between requests.
            if min(ms) <= 0 or sum(ms) > 1000 * elapsed:
                raise ValueError(f"Invalid latency for {group} repetition {r}")
            expected = dict(width=width, height=height, pixels=width * height, frames=len(ms),
                            mean_ms=mean(ms), median_ms=median(ms), first_frame_ms=ms[0],
                            p95_ms=quantiles(ms, n=100, method="inclusive")[94], fps=len(ms)/elapsed)
            for field, value in expected.items():
                check(row, field, value)
            totals.append(elapsed)
            rates.append(len(ms) / elapsed)

        # Image quality uses the first repetition only, with R100 as reference.
        detail = "reference"
        if group in lower:
            summary = quality[group,]
            check(summary, "frames", len(FRAMES))
            averages = {}
            for metric in ("ssim", "psnr_db"):
                values = [float(scores[group, i][metric]) for i in FRAMES]
                for prefix, fn in (("mean", mean), ("std", stdev), ("min", min)):
                    check(summary, f"{prefix}_{metric}", fn(values))
                averages[metric] = mean(values)
            detail = f"{averages['ssim']:.6f}  {averages['psnr_db']:.6f}"

        duration = mean(totals)
        print(f"{group:<5} {duration:8.5f} {baseline-duration:9.5f} "
              f"{100*(1-duration/baseline):8.4f} {mean(rates):10.5f}  "
              f"{min(rates):.3f}-{max(rates):.3f}  {detail}")
    print(f"Validated {len(runs)} runs, {len(timings)} timings and {len(scores)} frame comparisons.")


if __name__ == "__main__":
    main()

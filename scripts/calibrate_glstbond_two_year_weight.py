"""Calibrate GLSTBOND's 2-year interpolation weight on countries with an observed 2-year yield.

GLSTBOND estimates a 2-year government yield as 3m + w * (10y - 3m) for countries
without a daily 2-year series. A straight line in maturity gives
w = (2 - 0.25) / (10 - 0.25) = 0.179, but yield curves are concave, so the 2-year
point sits closer to the long end than a straight line implies. This script fits
w by least squares, with no intercept, on monthly averages of the observed
2-year yields of the United States (Fed curve SVENY02), the United Kingdom (Bank
of England) and Japan (Ministry of Finance), against OECD 3-month and 10-year
rates for the same country and month, over 1970 to the 2009 ETF splice.

    python scripts/calibrate_glstbond_two_year_weight.py
"""

from __future__ import annotations

import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_global_short_term_bonds as glstbond  # noqa: E402
import build_short_term_us_treasury as stt  # noqa: E402

END = "2009-01"


def monthly_average(daily: dict[str, float]) -> dict[str, float]:
    sums: dict[str, list[float]] = defaultdict(list)
    for day, value in daily.items():
        sums[day[:7]].append(value)
    return {month: sum(values) / len(values) for month, values in sums.items()}


def observed_two_year(raw_dir: Path) -> dict[str, dict[str, float]]:
    fed_csv, _, _ = stt.load_fed_curve(raw_dir)
    us = {str(row["Date"]): float(row["SVENY02"]) for row in stt.parse_fed_yield_curve_csv(fed_csv, date(2009, 1, 31))
          if "SVENY02" in row}
    return {
        "USA": monthly_average(us),
        "GBR": monthly_average(glstbond.fetch_boe_gilt_2y(raw_dir, False)),
        "JPN": monthly_average(glstbond.fetch_mof_jgb_2y(raw_dir, False)),
    }


def fit(points: list[tuple[float, float]]) -> float:
    return sum(x * y for x, y in points) / sum(x * x for x, _ in points)


def rmse(points: list[tuple[float, float]], weight: float) -> float:
    return math.sqrt(sum((y - weight * x) ** 2 for x, y in points) / len(points))


def main() -> None:
    raw_dir = ROOT / "sources" / "raw"
    short = glstbond.fetch_oecd_series(raw_dir, "IR3TIB01", "short_3m", False)
    long = glstbond.fetch_oecd_series(raw_dir, "IRLTLT01", "long_10y", False)
    pooled: list[tuple[float, float]] = []
    for iso, two_year in observed_two_year(raw_dir).items():
        points = []
        for month, value in two_year.items():
            if not ("1970-01" <= month < END):
                continue
            s, l = short.get(iso, {}).get(month), long.get(iso, {}).get(month)
            if s is None or l is None or abs(l - s) < 1e-9:
                continue
            points.append((l - s, value - s))
        if not points:
            continue
        pooled += points
        print(f"{iso}: {len(points)} months, w = {fit(points):.3f}, RMSE of 2y estimate "
              f"{rmse(points, fit(points)) * 1e4:.0f} bp (linear 0.179: {rmse(points, 0.1795) * 1e4:.0f} bp)")
    weight = fit(pooled)
    print(f"pooled: {len(pooled)} months, w = {weight:.3f}, RMSE {rmse(pooled, weight) * 1e4:.0f} bp "
          f"(linear 0.179: {rmse(pooled, 0.1795) * 1e4:.0f} bp)")


if __name__ == "__main__":
    main()

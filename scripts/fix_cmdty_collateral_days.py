"""One-off migration: accrue CMDTY's 1991-2006 BCOM collateral over calendar days.

The BCOM segment (1991-01-03 to 2006-02-06) added ^IRX T-bill collateral of
IRX/100/365 per observation, so weekends and holidays earned nothing. Each
published row's collateral rate is recovered exactly from its own total and
excess returns (^IRX is quoted to two or three decimals), and the total return becomes

    (1 + excess return) * (1 + IRX/100 * calendar days / 365) - 1.

Close (excess return) and every GSCI and DBC return are unchanged; Adj Close is
re-compounded from the last GSCI row, so DBC levels move by a constant factor.

    python scripts/fix_cmdty_collateral_days.py
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_broad_commodities as cmdty  # noqa: E402
import model_rechain  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    rows = model_rechain.load(root, "broad_commodities")
    if any(row["Quality Flag"] == cmdty.BCOM_FLAG and row["Source Notes"] == cmdty.BCOM_NOTES for row in rows):
        raise SystemExit("BCOM rows already use the calendar-day convention")
    updated: list[dict[str, str]] = []
    adjusted: Decimal | None = None
    previous_day: str | None = None
    worst_rate_error = Decimal("0")
    changed = 0
    for row in rows:
        row = dict(row)
        if row["Quality Flag"] == cmdty.BCOM_FLAG:
            excess, total = Decimal(row["Price Return"]), Decimal(row["Total Return"])
            implied = ((1 + total) / (1 + excess) - 1) * 36500
            rate = implied.quantize(Decimal("0.001"))
            worst_rate_error = max(worst_rate_error, abs(implied - rate))
            elapsed = (date.fromisoformat(row["Date"]) - date.fromisoformat(previous_day)).days
            if elapsed != 1:  # one-day steps already accrued one day; keep their published values
                row["Total Return"] = cmdty.round_float((1 + excess) * (1 + rate / 100 * elapsed / 365) - 1)
                changed += 1
            row["Source Notes"] = cmdty.BCOM_NOTES
        if adjusted is not None and row["Quality Flag"] != "backcalculated_gsci_daily_excess_and_total_return":
            adjusted *= 1 + Decimal(row["Total Return"])
            row["Adj Close"] = cmdty.round_float(adjusted)
        else:
            adjusted = Decimal(row["Adj Close"])
        updated.append(row)
        previous_day = row["Date"]
    if worst_rate_error > Decimal("0.0001"):
        raise SystemExit(f"Recovered collateral rates are not ^IRX quotes (error {worst_rate_error})")
    print(f"BCOM rows with more than one calendar day re-accrued: {changed}; rate recovery error {worst_rate_error:.2E}")
    model_rechain.write_dataset(root, "broad_commodities", updated, {
        "reason": "BCOM collateral accrued over calendar days instead of one day per observation",
        "rows_replaced": changed, "segment_flag": cmdty.BCOM_FLAG,
        "method": "IRX recovered from each published row; total = (1 + excess) * (1 + IRX/100 * days/365) - 1"})


if __name__ == "__main__":
    main()

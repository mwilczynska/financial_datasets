"""One-off migration: add 1969-12-31 base rows to CMDTY, GOLDPM and GOLD2X.

These three datasets kept their 1970-01-02 start when the others gained a base row
(scripts/add_1969_base_rows.py). Their sources:

1. CMDTY: Goldman Sachs' monthly GSCI history sets spot, ER and TR to 100 at
   December 1969, the level of the daily series on 1970-01-02. The base row is 100
   for both levels and the 1970-01-02 return is zero; every published level is kept.
2. GOLDPM: the LBMA feed is no longer downloadable. The base close is 35.20 USD/oz,
   the last 1969 London PM fixing in goldpriceoz.com's transcription of LBMA history.
   It is checked against the Bundesbank Frankfurt fixing converted at BIS DEM/USD.
   Close prices are unchanged; Adj Close from 1970-01-02 carries two more days of GLD
   expense drag, so it scales by one constant factor.
3. GOLD2X: the 2x daily-reset model step on GOLDPM's new 1970-01-02 return with the
   1970-01-02 ^IRX rate, as for the other leveraged datasets.

    python scripts/add_1969_base_rows_gold_cmdty.py --frankfurt sources/raw/gold_bundesbank_frankfurt_fixing_1968_1975.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_broad_commodities as cmdty  # noqa: E402
import build_global_bonds as glbond  # noqa: E402
import build_gold as gold  # noqa: E402
import build_gold_2x as gold2x  # noqa: E402
import model_rechain  # noqa: E402

BASE = "1969-12-31"
FIRST = "1970-01-02"
REASON = "Added the 1969-12-31 base observation so the 1970-01-02 return is published"


def frankfurt_check(path: Path) -> dict:
    """USD return of the Frankfurt fixing over 1969-12-31 -> 1970-01-02 and the implied London base."""
    prices = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        cells = line.split(",")
        if len(cells) >= 2 and len(cells[0]) == 10 and cells[0][4] == "-" and cells[1] not in (".", ""):
            prices[cells[0]] = float(cells[1])
    fx = glbond.fetch_bis_fx(ROOT / "sources/raw", False)["DEU"]
    usd_return = (prices[FIRST] / fx[FIRST]) / (prices[BASE] / fx[BASE]) - 1
    return {"frankfurt_dm_per_kg": [prices[BASE], prices[FIRST]], "bis_dem_usd_chained": [fx[BASE], fx[FIRST]],
            "frankfurt_usd_return": round(usd_return, 6)}


def stage_cmdty() -> tuple[list[dict[str, str]], dict]:
    rows = model_rechain.load(ROOT, "broad_commodities")
    first = rows[0]
    if first["Date"] != FIRST or (first["Close"], first["Adj Close"]) != ("100", "100") or first["Price Return"]:
        raise SystemExit("CMDTY does not start with the expected 1970-01-02 base")
    base = cmdty.make_row(BASE, Decimal(100), Decimal(100), None, None, cmdty.GSCI_FLAG, cmdty.BASE_SOURCE, cmdty.BASE_NOTES)
    rows = [base, {**first, "Price Return": "0", "Total Return": "0"}, *rows[1:]]
    cmdty.validate_rows(rows)
    return rows, {"reason": REASON, "method": "GSCI December 1969 base level 100; 1970-01-02 return zero; levels unchanged"}


def stage_gold(check: dict) -> tuple[list[dict[str, str]], dict, Decimal]:
    rows = model_rechain.load(ROOT, "gold")
    first = rows[0]
    if first["Date"] != FIRST or first["Quality Flag"] != gold.MODEL_FLAG or first["Close"] != first["Adj Close"]:
        raise SystemExit("GOLDPM does not start with the expected 1970-01-02 model row")
    close = float(first["Close"])
    days = (date.fromisoformat(FIRST) - date.fromisoformat(BASE)).days
    fee = 1.0 - gold.GLD_EXPENSE_RATIO * days / gold.EXPENSE_DAY_COUNT
    new_first_adj = gold.BASE_CLOSE * (close / gold.BASE_CLOSE) * fee
    price_return = gold.round_float(close / gold.BASE_CLOSE - 1)
    total_return = gold.round_float(new_first_adj / gold.BASE_CLOSE - 1)
    scale = new_first_adj / float(first["Adj Close"])
    output = [gold._emit(BASE, gold.BASE_CLOSE, gold.BASE_CLOSE, "", "", gold.BASE_FLAG, gold.BASE_SOURCE, gold.BASE_NOTES)]
    for index, row in enumerate(rows):
        updated = dict(row)
        updated["Adj Close"] = gold.round_float(float(row["Adj Close"]) * scale)
        if index == 0:
            updated["Price Return"], updated["Total Return"] = price_return, total_return
        output.append(updated)
    implied = close / (1 + check["frankfurt_usd_return"])
    return output, {"reason": REASON, "base_close": gold.BASE_CLOSE, "base_source": gold.BASE_SOURCE,
                    "frankfurt_cross_check": {**check, "implied_london_base_close": round(implied, 4)},
                    "adj_close_scale": repr(scale)}, Decimal(price_return)


def stage_gold2x(goldpm_first_return: Decimal) -> tuple[list[dict[str, str]], dict]:
    rows = model_rechain.load(ROOT, "gold_2x")
    first = rows[0]
    if first["Date"] != FIRST or first["Quality Flag"] != gold2x.SYNTH_FLAG:
        raise SystemExit("GOLD2X does not start with the expected 1970-01-02 model row")
    irx = gold2x.make_irx_lookup(json.loads((ROOT / "sources/raw/gold_2x_yahoo_irx_chart.json").read_text(encoding="utf-8")))
    rate = irx(FIRST)
    if not rate:
        raise SystemExit("No ^IRX rate for 1970-01-02")
    base = {key: "" for key in first}
    base.update(Date=BASE, Close="100", **{"Adj Close": "100"}, Source=first["Source"],
                **{"Quality Flag": first["Quality Flag"], "Source Notes": first["Source Notes"]})
    value = gold2x._synthetic_return(goldpm_first_return, rate, Decimal(2))
    rebuilt = model_rechain.rechain([base, *rows], {FIRST: (value, value)})
    return rebuilt, {"reason": REASON, "method": f"2x daily-reset model on the GOLDPM 1970-01-02 return; ^IRX {rate}"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--frankfurt", type=Path, required=True, help="Bundesbank BBEX3.D.XAU.DEM.EA.AC.C01 CSV")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    check = frankfurt_check(args.frankfurt)
    outputs = {"broad_commodities": stage_cmdty()}
    gold_rows, gold_note, goldpm_first = stage_gold(check)
    outputs["gold"] = (gold_rows, gold_note)
    outputs["gold_2x"] = stage_gold2x(goldpm_first)
    for stem, (rows, note) in outputs.items():
        print(f"{stem}: {rows[0]['Date']} {rows[0]['Close']}; {rows[1]['Date']} return {rows[1]['Total Return']}; "
              f"last Adj Close {rows[-1]['Adj Close']}")
    print("Frankfurt cross-check:", gold_note["frankfurt_cross_check"])
    if args.dry_run:
        print("Dry run: no files written")
        return
    for stem, (rows, note) in outputs.items():
        model_rechain.write_dataset(ROOT, stem, rows, note)
        print(f"Wrote {stem}")


if __name__ == "__main__":
    main()

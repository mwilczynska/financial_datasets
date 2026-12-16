"""One-off migration: add a 1969-12-31 base row so the 1970-01-02 return is published.

Before December 2026 every market dataset began on 1970-01-02 with no return, so
the move from the last 1969 close to the first 1970 close was missing from
January 1970. This script prepends a 1969-12-31 row to each dataset whose
sources quote that day and fills in the 1970-01-02 return, matching what the
builders (now starting at 1969-12-31) produce:

1. USLCAP (^GSPC close and the French/CRSP Hi 30 return), STT, ITT and LTT (Fed
   curve and H.15 model; ITT's January now anchors to the full McCulloch-Kwon
   month) and the three FX pairs (BIS daily rates; AUD from the sterling peg).
2. GLSTOCK (its early path rebuilt from the updated USLCAP), GLBOND and GLSTBOND
   (their early paths rebuilt on the longer grid; only the change is applied).
3. The nine leveraged model datasets built on those bases (^IRX financing).

Normalized indexes restart at 100 on 1969-12-31; every published return except
those of the first 1970 days touched above is kept, so levels move by a constant
factor. CMDTY (the GSCI workbook starts on 1970-01-02), GOLDPM and GOLD2X (LBMA
history is no longer freely downloadable) and calendar-daily CPI are unchanged.
Those three gained base rows later (scripts/add_1969_base_rows_gold_cmdty.py).

    python scripts/add_1969_base_rows.py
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

import build_global_bonds as glbond  # noqa: E402
import build_global_short_term_bonds as glstbond  # noqa: E402
import build_global_stocks as glstock  # noqa: E402
import build_intermediate_term_us_treasury as itt  # noqa: E402
import build_intermediate_treasury_3x as itt3x  # noqa: E402
import build_long_term_treasury_3x as ltt3x  # noqa: E402
import build_long_term_us_treasury as ltt  # noqa: E402
import build_short_term_us_treasury as stt  # noqa: E402
import build_us_large_cap_3x_sp500 as us3x  # noqa: E402
import build_us_large_cap_sp500 as uslcap  # noqa: E402
import fx_rates  # noqa: E402
import leveraged_2x  # noqa: E402
import model_rechain  # noqa: E402
from incremental_update import round_number  # noqa: E402

BASE = "1969-12-31"
FIRST = "1970-01-02"
REASON = "Added the 1969-12-31 base observation so the 1970-01-02 return is published"


def base_row(template: dict[str, str], close: str, adjusted: str, **fields: str) -> dict[str, str]:
    row = {key: "" for key in template}
    row.update(Date=BASE, Close=close, **{"Adj Close": adjusted}, Source=template["Source"],
               **{"Quality Flag": template["Quality Flag"], "Source Notes": template["Source Notes"]})
    row.update(fields)
    return row


def published_at(root: Path, ref: str, stem: str) -> list[dict[str, str]]:
    """A processed dataset as committed at `ref`."""
    import csv
    import io
    import subprocess
    text = subprocess.run(["git", "show", f"{ref}:data/processed/{stem}.csv"], cwd=root, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout
    return list(csv.DictReader(io.StringIO(text)))


def changed_returns(old: list[dict[str, str]], new: list[dict[str, str]]) -> int:
    published = {row["Date"]: (row["Price Return"], row["Total Return"]) for row in old}
    return sum(1 for row in new if row["Date"] in published and published[row["Date"]] != (row["Price Return"], row["Total Return"]))


def stage_bases(root: Path, raw_dir: Path) -> dict[str, tuple[list[dict[str, str]], dict]]:
    outputs: dict[str, tuple[list[dict[str, str]], dict]] = {}

    rows = model_rechain.load(root, uslcap.ASSET_ID)
    payload = uslcap.fetch_chart(uslcap.YAHOO_PRICE_SYMBOL, date(1970, 1, 6), start_date=date(1969, 12, 29))
    yahoo = {row["Date"]: row for row in uslcap.chart_rows(payload)}
    french_zip, french_mode = uslcap.fetch_ken_french_zip(raw_dir)
    hi30 = uslcap.load_ken_french_hi30_returns(french_zip)
    base = yahoo[BASE]
    first = dict(rows[0])
    first["Price Return"] = uslcap.round_float(float(first["Close"]) / float(base["Close"]) - 1)
    first["Total Return"] = uslcap.round_decimal(hi30[FIRST])
    updated = [base_row(rows[0], base["Close"], base["Close"], Open=base["Open"], High=base["High"],
                        Low=base["Low"], Volume=base["Volume"]), first, *[dict(row) for row in rows[1:]]]
    adjusted = Decimal(updated[0]["Close"])
    for row in updated[1:]:
        adjusted *= Decimal("1") + Decimal(row["Total Return"])
        row["Adj Close"] = uslcap.round_decimal(adjusted)
    outputs[uslcap.ASSET_ID] = (updated, {"reason": REASON, "first_return": first["Total Return"],
                                          "inputs": {"^GSPC": "Yahoo chart 1969-12-29..1970-01-06",
                                                     "kenneth_french_hi30": str(french_zip.name), "mode": french_mode}})

    for module in (stt, itt, ltt):
        rows = model_rechain.load(root, module.ASSET_ID)
        stop_before = next(row["Date"] for row in rows if row["Quality Flag"] not in module.MODEL_FLAGS)
        levels, sources = module.rebuild_model_levels(raw_dir, stop_before)
        if min(levels) != BASE:
            raise SystemExit(f"{module.ASSET_ID}: rebuilt model starts {min(levels)}")
        source, notes = module.MODEL_LABELS[str(levels[BASE].get("Quality Flag", module.FED_SYNTHETIC_FLAG))]
        flag = str(levels[BASE].get("Quality Flag", module.FED_SYNTHETIC_FLAG))
        extended = [base_row(rows[0], "100", "100", Source=source, **{"Quality Flag": flag, "Source Notes": notes}), *rows]
        replacements = model_rechain.model_step_replacements(extended, module.MODEL_FLAGS, levels)
        relabels = {}
        for day, level in levels.items():
            label = str(level.get("Quality Flag", module.FED_SYNTHETIC_FLAG))
            relabels[day] = (module.MODEL_LABELS[label][0], label, module.MODEL_LABELS[label][1])
        rebuilt = model_rechain.rechain(extended, replacements, relabels)
        outputs[module.ASSET_ID] = (rebuilt, {"reason": REASON, "returns_changed": changed_returns(rows, rebuilt),
                                              "inputs": sources})

    session = fx_rates.session_with_retries()
    gbp, _ = fx_rates.load_bis(raw_dir, session, "GB", "GBP", False)
    for stem, pair in fx_rates.PAIRS.items():
        rows = model_rechain.load(root, stem)
        bis, record = fx_rates.load_bis(raw_dir, session, pair.bis_area, pair.bis_currency, False)
        if BASE in bis:
            levels = {day: Decimal(1) / bis[day] for day in (BASE, FIRST)}
            note = record
        else:
            ratio = fx_rates.peg_ratio(bis, gbp)
            levels = {day: Decimal(1) / (gbp[day] * ratio) for day in (BASE, FIRST)}
            note = {"sterling_peg_ratio": round_number(ratio)}
        change = round_number(levels[FIRST] / levels[BASE] - Decimal("1"))
        first = dict(rows[0], **{"Price Return": change, "Total Return": change})
        if Decimal(first["Close"]) != Decimal(round_number(levels[FIRST])):
            raise SystemExit(f"{stem}: published 1970-01-02 rate {first['Close']} differs from the source")
        level = round_number(levels[BASE])
        outputs[stem] = ([base_row(rows[0], level, level), first, *rows[1:]], {"reason": REASON, "inputs": note})
    return outputs


def stage_global(root: Path, raw_dir: Path, old_base: dict[str, dict[str, Decimal]],
                 new_base: dict[str, dict[str, Decimal]]) -> dict[str, tuple[list[dict[str, str]], dict]]:
    outputs: dict[str, tuple[list[dict[str, str]], dict]] = {}

    rows = model_rechain.load(root, glstock.ASSET_ID)
    early_flags = {glstock.MSCI_ANNUAL_SCALED_FLAG, glstock.GLOBAL_PATH_GAP_FLAG}
    end_before = next(row["Date"] for row in rows if row["Quality Flag"] not in early_flags)
    uslcap_returns = glstock.load_uslcap_returns(root / "data" / "processed" / "us_large_cap_sp500.csv")
    exus, sources = glstock.load_exus_path(raw_dir, uslcap_returns, end_before)
    path = glstock.global_path_returns(uslcap_returns, end_before, exus)
    extended = [base_row(rows[0], "100", "100"), *rows]
    replacements = {day: (value, value) for day, (value, _) in path.items()}
    rebuilt = model_rechain.rechain(extended, replacements)
    outputs[glstock.ASSET_ID] = (rebuilt, {"reason": REASON, "returns_changed": changed_returns(rows, rebuilt), "inputs": sources})

    for module, leg, stem in ((glbond, "intermediate_term_us_treasury", glbond.ASSET_ID),
                              (glstbond, "short_term_us_treasury", glstbond.ASSET_ID)):
        rows = model_rechain.load(root, stem)
        blend_start = json.loads((root / "sources" / "manifests" / f"{stem}_build.json").read_text(encoding="utf-8"))["blend_start"]
        keyword = "itt_returns" if module is glbond else "stt_returns"
        old_path = module.rebuild_early_path(root, blend_start, grid_start="1970-01-01", **{keyword: old_base[leg]})
        published = {row["Date"]: Decimal(row["Price Return"]) for row in rows[1:] if row["Quality Flag"] == module.EARLY_FLAG}
        drift = max(abs(published[day] - old_path[day]) for day in published)
        print(f"{stem}: baseline rebuild vs published, max difference {drift}")
        if drift > Decimal("1e-7"):
            raise SystemExit(f"{stem}: baseline does not reproduce the published path")
        new_path = module.rebuild_early_path(root, blend_start, **{keyword: new_base[leg]})
        replacements: model_rechain.Returns = {}
        for row in rows[1:]:
            day = row["Date"]
            if row["Quality Flag"] != module.EARLY_FLAG:
                continue
            gross_old, net_old = Decimal(row["Price Return"]), Decimal(row["Total Return"])
            gross_new = gross_old + new_path[day] - old_path[day]
            if gross_new != gross_old:
                net_new = (Decimal("1") + gross_new) * (Decimal("1") + net_old) / (Decimal("1") + gross_old) - Decimal("1")
                replacements[day] = (gross_new, net_new)
        gross_first = new_path[FIRST]
        if module is glstbond:
            fee = glstbond.REPRESENTATIVE_FEE_ANNUAL * Decimal(2) / Decimal("365")
            replacements[FIRST] = (gross_first, (Decimal("1") + gross_first) * (Decimal("1") - fee) - Decimal("1"))
        else:
            replacements[FIRST] = (gross_first, gross_first)
        rebuilt = model_rechain.rechain([base_row(rows[0], "100", "100"), *rows], replacements)
        outputs[stem] = (rebuilt, {"reason": REASON, "returns_changed": changed_returns(rows, rebuilt),
                                   "method": "published return + (path on the 1969-12-31 grid - path on the old grid)"})
    return outputs


def stage_leveraged(root: Path, raw_dir: Path, old_base: dict[str, dict[str, Decimal]],
                    new_base: dict[str, dict[str, Decimal]]) -> dict[str, tuple[list[dict[str, str]], dict]]:
    irx = leveraged_2x.make_irx_lookup(json.loads((raw_dir / "us_large_cap_2x_sp500_yahoo_irx_chart.json").read_text(encoding="utf-8")))
    if not irx(FIRST):
        raise SystemExit("No ^IRX rate for 1970-01-02")
    specs = [(stem, config.base_asset_id, Decimal("2"), config.synth_flag,
              lambda u, config=config: leveraged_2x.synthetic_return(config, u, irx(FIRST), Decimal(2)))
             for stem, config in leveraged_2x.CONFIGS.items() if config.asset_id != "gold_2x"]
    for module in (us3x, itt3x, ltt3x):
        specs.append((module.ASSET_ID, module.BASE_ASSET_ID, module.LEVERAGE, module.SYNTH_FLAG,
                      lambda u, module=module: module._synthetic_return(u, irx(FIRST), Decimal(2))))
    outputs: dict[str, tuple[list[dict[str, str]], dict]] = {}
    for stem, base, leverage, flag, first_return in specs:
        rows = model_rechain.load(root, stem)
        if rows[0]["Quality Flag"] != flag:
            raise SystemExit(f"{stem}: first row is not a model row")
        extended = [base_row(rows[0], "100", "100"), *rows]
        replacements = model_rechain.leveraged_replacements(extended, [flag], leverage, old_base[base], new_base[base])
        value = first_return(new_base[base][FIRST])
        replacements[FIRST] = (value, value)
        rebuilt = model_rechain.rechain(extended, replacements)
        outputs[stem] = (rebuilt, {"reason": REASON, "returns_changed": changed_returns(rows, rebuilt),
                                   "method": f"{leverage}x daily-reset model on the base 1970-01-02 return; ^IRX {irx(FIRST)}"})
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--baseline-ref", default="HEAD", help="Git revision holding the datasets before the base rows.")
    args = parser.parse_args()
    root = args.root.resolve()
    raw_dir = root / "sources" / "raw"
    bases = ("us_large_cap_sp500", "short_term_us_treasury", "intermediate_term_us_treasury",
             "long_term_us_treasury", "global_stocks", "global_bonds")
    old_base = {stem: model_rechain.total_returns(published_at(root, args.baseline_ref, stem)) for stem in bases}

    def write(outputs):
        for stem, (rows, note) in outputs.items():
            if model_rechain.load(root, stem)[0]["Date"] == BASE:
                print(f"{stem}: base row already present; skipped")
                continue
            print(f"{stem}: first {rows[0]['Date']} {rows[1]['Date']} return {rows[1]['Total Return']}; "
                  f"{note.get('returns_changed', 1)} published returns changed")
            if not args.dry_run:
                model_rechain.write_dataset(root, stem, rows, note)

    if model_rechain.load(root, "us_large_cap_sp500")[0]["Date"] != BASE:
        write(stage_bases(root, raw_dir))
        if args.dry_run:
            print("Dry run stops after the base datasets (later stages read the written files)")
            return
    if model_rechain.load(root, "global_stocks")[0]["Date"] != BASE:
        write(stage_global(root, raw_dir, old_base, {stem: model_rechain.total_returns(model_rechain.load(root, stem)) for stem in bases}))
    new_base = {stem: model_rechain.total_returns(model_rechain.load(root, stem)) for stem in bases}
    write(stage_leveraged(root, raw_dir, old_base, new_base))


if __name__ == "__main__":
    main()

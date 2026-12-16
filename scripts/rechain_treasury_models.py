"""Rebuild the STT, ITT and LTT model segments and re-chain the datasets built on them.

Run after changing the Treasury model in ``src/treasury_model.py`` or the yield
inputs of a Treasury builder. The script

1. rebuilds each base dataset's Fed-model rows from the cached (or freshly
   fetched) Federal Reserve curve and ^TYX inputs with the builder's own code,
   keeping every observed VFI*X/VUSTX/SHY/IEF/TLT return as published;
2. repairs the five leveraged Treasury datasets, GLSTBOND and GLBOND2X from
   the change in each base's daily total return (see ``src/model_rechain.py``);
3. reruns GLBOND's JST-anchored path with the published and the corrected ITT
   from cached static inputs and applies only the difference;
4. writes CSV, Parquet and build metadata for every dataset that changed.

    python scripts/rechain_treasury_models.py --reason "..."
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
import build_intermediate_term_us_treasury as itt  # noqa: E402
import build_intermediate_treasury_3x as itt3x  # noqa: E402
import build_long_term_treasury_3x as ltt3x  # noqa: E402
import build_long_term_us_treasury as ltt  # noqa: E402
import build_short_term_us_treasury as stt  # noqa: E402
import leveraged_2x  # noqa: E402
import model_rechain  # noqa: E402
from historical_sources import source_record  # noqa: E402


BASES = {
    "short_term_us_treasury": stt,
    "intermediate_term_us_treasury": itt,
    "long_term_us_treasury": ltt,
}
LEVERAGED = (
    ("short_term_us_treasury_2x", "short_term_us_treasury", Decimal("2"),
     leveraged_2x.CONFIGS["short_term_us_treasury_2x"].synth_flag),
    ("intermediate_term_us_treasury_2x", "intermediate_term_us_treasury", Decimal("2"),
     leveraged_2x.CONFIGS["intermediate_term_us_treasury_2x"].synth_flag),
    ("long_term_us_treasury_2x", "long_term_us_treasury", Decimal("2"),
     leveraged_2x.CONFIGS["long_term_us_treasury_2x"].synth_flag),
    ("intermediate_term_us_treasury_3x", "intermediate_term_us_treasury", itt3x.LEVERAGE, itt3x.SYNTH_FLAG),
    ("long_term_us_treasury_3x", "long_term_us_treasury", ltt3x.LEVERAGE, ltt3x.SYNTH_FLAG),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reason", required=True, help="Recorded in each changed dataset's build metadata.")
    parser.add_argument("--refresh-historical-sources", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Report changes without writing files.")
    return parser.parse_args()


def rebuilt_model_levels(stem: str, rows: list[dict[str, str]], raw_dir: Path, refresh: bool) -> tuple[dict, dict]:
    module = BASES[stem]
    flag = module.FED_SYNTHETIC_FLAG
    stop_before = next(row["Date"] for row in rows if row["Quality Flag"] != flag)
    fed_csv, fed_mode, fed_path = module.load_fed_curve(raw_dir, refresh)
    fed_rows = module.parse_fed_yield_curve_csv(fed_csv, date.fromisoformat(stop_before))
    sources = {"fed_nominal_yield_curve": source_record(fed_path, fed_mode)}
    if module is ltt:
        tyx, tyx_mode, tyx_path = ltt.load_tyx_yields(raw_dir, date.fromisoformat(stop_before), refresh)
        sources["^TYX"] = source_record(tyx_path, tyx_mode)
        return ltt.build_fed_synthetic_rows(fed_rows, stop_before, tyx), sources
    return module.build_fed_synthetic_rows(fed_rows, stop_before), sources


def glbond_paths(root: Path, raw_dir: Path, old_itt: dict[str, Decimal], new_itt: dict[str, Decimal]):
    """GLBOND's JST-anchored daily path rebuilt with the published and the corrected ITT."""
    manifest = json.loads((root / "sources" / "manifests" / f"{glbond.ASSET_ID}_build.json").read_text(encoding="utf-8"))
    blend_start = manifest["blend_start"]
    annual_returns, weights_by_year = glbond.jst_basket(glbond.parse_jst_rows(glbond.cached_binary(
        raw_dir, f"{glbond.ASSET_ID}_jst_macrohistory_r6.xlsx", glbond.JST_URL, False, "JST Macrohistory workbook")))
    fx_levels = glbond.fetch_bis_fx(raw_dir, False)
    yields = glbond.fetch_oecd_yields(raw_dir, False)
    base_dates = glbond.load_base_dates(root / "data" / "processed" / "us_large_cap_sp500.csv", date.today())
    grid = [day for day in base_dates if glbond.START_DATE.isoformat() <= day < blend_start]
    grid_set = set(grid)
    other_legs = {
        "JPN": glbond.daily_bond_returns_from_yields(glbond.fetch_mof_jgb_10y(raw_dir, False), base_dates),
        "GBR": glbond.daily_bond_returns_from_yields(glbond.fetch_boe_gilt_10y(raw_dir, False), base_dates),
    }
    paths = []
    for itt_returns in (old_itt, new_itt):
        override = {iso: {day: value for day, value in series.items() if day in grid_set}
                    for iso, series in {"USA": itt_returns, **other_legs}.items()}
        paths.append(glbond.build_early_daily_returns(grid, weights_by_year, fx_levels, yields, annual_returns, override))
    return paths[0], paths[1]


def growth(rows: list[dict[str, str]], end: str) -> float:
    selected = [row for row in rows if row["Date"] <= end]
    return float(Decimal(selected[-1]["Adj Close"]) / Decimal(selected[0]["Adj Close"]))


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    raw_dir = root / "sources" / "raw"
    outputs: dict[str, tuple[list[dict[str, str]], dict]] = {}
    old_base: dict[str, dict[str, Decimal]] = {}
    new_base: dict[str, dict[str, Decimal]] = {}

    for stem, module in BASES.items():
        rows = model_rechain.load(root, stem)
        levels, sources = rebuilt_model_levels(stem, rows, raw_dir, args.refresh_historical_sources)
        replacements = model_rechain.model_step_replacements(rows, module.FED_SYNTHETIC_FLAG, levels)
        rebuilt = model_rechain.rechain(rows, replacements)
        old_base[stem] = model_rechain.total_returns(rows)
        new_base[stem] = model_rechain.total_returns(rebuilt)
        last_model = max(replacements)
        print(f"{stem}: {len(replacements)} model returns; growth to {last_model} "
              f"{growth(rows, last_model):.4f} -> {growth(rebuilt, last_model):.4f}")
        outputs[stem] = (rebuilt, {"reason": args.reason, "segment_flag": module.FED_SYNTHETIC_FLAG,
                                   "rows_replaced": len(replacements), "inputs": sources})

    for stem, base, leverage, flag in LEVERAGED:
        rows = model_rechain.load(root, stem)
        replacements = model_rechain.leveraged_replacements(rows, [flag], leverage, old_base[base], new_base[base])
        rebuilt = model_rechain.rechain(rows, replacements)
        print(f"{stem}: {len(replacements)} model returns shifted by {leverage} x base change")
        outputs[stem] = (rebuilt, {"reason": args.reason, "segment_flag": flag, "rows_replaced": len(replacements),
                                   "method": f"return + {leverage} x change in {base} daily total return"})

    stem = glstbond.ASSET_ID
    rows = model_rechain.load(root, stem)
    jst_bytes = glstbond.cached_binary(raw_dir, f"{stem}_jst_macrohistory_r6.xlsx", glstbond.JST_URL, False,
                                       "JST Macrohistory workbook")
    _, weights_by_year = glstbond.jst_basket(glstbond.parse_jst_rows(jst_bytes))
    us_weight = {year: weights["USA"] for year, weights in weights_by_year.items() if "USA" in weights}
    replacements = model_rechain.basket_leg_replacements(
        rows, glstbond.EARLY_FLAG, us_weight, old_base["short_term_us_treasury"], new_base["short_term_us_treasury"],
    )
    rebuilt = model_rechain.rechain(rows, replacements)
    print(f"{stem}: {len(replacements)} basket returns shifted by the U.S. GDP weight x STT change")
    outputs[stem] = (rebuilt, {"reason": args.reason, "segment_flag": glstbond.EARLY_FLAG,
                               "rows_replaced": len(replacements),
                               "method": "gross + JST prior-year U.S. GDP weight x change in STT daily total return; "
                                         "net keeps its published fee factor",
                               "inputs": {"jst": source_record(raw_dir / f"{stem}_jst_macrohistory_r6.xlsx", "cached")}})

    stem = glbond.ASSET_ID
    rows = model_rechain.load(root, stem)
    old_path, new_path = glbond_paths(root, raw_dir, old_base["intermediate_term_us_treasury"],
                                      new_base["intermediate_term_us_treasury"])
    replacements = model_rechain.delta_replacements(rows, glbond.EARLY_FLAG, old_path, new_path)
    rebuilt = model_rechain.rechain(rows, replacements)
    print(f"{stem}: {len(replacements)} JST-anchored returns changed by the rebuilt path's ITT difference")
    outputs[stem] = (rebuilt, {"reason": args.reason, "segment_flag": glbond.EARLY_FLAG,
                               "rows_replaced": len(replacements),
                               "method": "published return + (path rebuilt with corrected ITT - path rebuilt with "
                                         "published ITT); annual JST anchors unchanged"})

    stem, config = "global_bonds_2x", leveraged_2x.CONFIGS["global_bonds_2x"]
    rows = model_rechain.load(root, stem)
    replacements = model_rechain.leveraged_replacements(
        rows, [config.synth_flag], Decimal("2"),
        model_rechain.total_returns(model_rechain.load(root, glbond.ASSET_ID)), model_rechain.total_returns(rebuilt),
    )
    outputs[stem] = (model_rechain.rechain(rows, replacements),
                     {"reason": args.reason, "segment_flag": config.synth_flag, "rows_replaced": len(replacements),
                      "method": "return + 2 x change in global_bonds daily total return"})
    print(f"{stem}: {len(replacements)} model returns shifted by 2 x GLBOND change")

    if args.dry_run:
        print("Dry run: no files written")
        return
    for stem, (rows, note) in outputs.items():
        model_rechain.write_dataset(root, stem, rows, note)
        print(f"Wrote {stem}")


if __name__ == "__main__":
    main()

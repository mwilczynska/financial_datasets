"""Rebuild GLSTOCK's pre-Fama/French model rows and re-chain GLSTOCK and GLSTOCK2X.

The early segment (1970-01-02 until the Fama/French developed daily series starts)
is rebuilt with the builder's own code from the processed USLCAP dataset and the
cached OECD share price, JST and BIS FX inputs. Fama/French and VT returns are
published unchanged. GLSTOCK2X model returns move by twice GLSTOCK's change in
daily return.

    python scripts/rechain_global_stocks.py --reason "..."
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_global_stocks as glstock  # noqa: E402
import leveraged_2x  # noqa: E402
import model_rechain  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--refresh-historical-sources", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    raw_dir = root / "sources" / "raw"
    stem = glstock.ASSET_ID
    rows = model_rechain.load(root, stem)
    early_flags = {glstock.MSCI_ANNUAL_SCALED_FLAG, glstock.GLOBAL_PATH_GAP_FLAG, *glstock.LEGACY_EARLY_FLAGS}
    early_dates = [row["Date"] for row in rows if row["Quality Flag"] in early_flags]
    end_before = next(row["Date"] for row in rows if row["Quality Flag"] not in early_flags)

    uslcap = glstock.load_uslcap_returns(root / "data" / "processed" / "us_large_cap_sp500.csv")
    exus, sources = glstock.load_exus_path(raw_dir, uslcap, end_before, args.refresh_historical_sources)
    path = glstock.global_path_returns(uslcap, end_before, exus)
    missing = [day for day in early_dates[1:] if day not in path]
    if missing:
        raise SystemExit(f"Rebuilt path lacks {len(missing)} published dates, first {missing[0]}")

    labels = {
        glstock.MSCI_ANNUAL_SCALED_FLAG: (glstock.MSCI_ANNUAL_SOURCE, glstock.MSCI_ANNUAL_SCALED_FLAG, glstock.MSCI_ANNUAL_NOTES),
        glstock.GLOBAL_PATH_GAP_FLAG: (glstock.GLOBAL_PATH_GAP_SOURCE, glstock.GLOBAL_PATH_GAP_FLAG, glstock.GLOBAL_PATH_GAP_NOTES),
    }
    replacements = {day: (path[day][0], path[day][0]) for day in early_dates[1:]}
    relabels = {day: labels[path[day][1]] for day in early_dates[1:]}
    relabels[early_dates[0]] = labels[glstock.MSCI_ANNUAL_SCALED_FLAG]
    rebuilt = model_rechain.rechain(rows, replacements, relabels)
    print(f"{stem}: {len(replacements)} early returns rebuilt before {end_before}")
    outputs = {stem: (rebuilt, {"reason": args.reason, "rows_replaced": len(replacements),
                                "segment_flags": sorted(labels), "inputs": sources})}

    config = leveraged_2x.CONFIGS["global_stocks_2x"]
    leveraged = model_rechain.load(root, config.asset_id)
    shifts = model_rechain.leveraged_replacements(
        leveraged, [config.synth_flag], Decimal("2"), model_rechain.total_returns(rows), model_rechain.total_returns(rebuilt),
    )
    outputs[config.asset_id] = (model_rechain.rechain(leveraged, shifts), {
        "reason": args.reason, "segment_flag": config.synth_flag, "rows_replaced": len(shifts),
        "method": "return + 2 x change in global_stocks daily total return"})
    print(f"{config.asset_id}: {len(shifts)} model returns shifted by 2 x GLSTOCK change")

    if args.dry_run:
        print("Dry run: no files written")
        return
    for name, (dataset, note) in outputs.items():
        if model_rechain.write_if_changed(root, name, dataset, note):
            print(f"Wrote {name}")
        else:
            print(f"{name} unchanged")
    manifest = root / "sources" / "manifests" / f"{stem}_build.json"
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for row in rebuilt:
        counts[row["Quality Flag"]] = counts.get(row["Quality Flag"], 0) + 1
    metadata["segment_counts"] = counts
    metadata.setdefault("historical_sources", {}).update(sources)
    manifest.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

"""Re-chain GLBOND and GLBOND2X after a change to GLBOND's JST-anchored model path.

The path is rebuilt twice from the cached static inputs (JST, BIS, OECD, MoF,
BoE and the processed ITT): once as published (the baseline) and once with the
current code. Only the difference is added to the published model returns, so
the BND/BWX blend and any incidental source revisions stay out of the change.
GLBOND2X model returns then move by twice GLBOND's change in daily return.

Baselines:
    --baseline-ref REF      the model as of a git revision that already has
                            ``rebuild_early_path``
    --baseline-jst-rates    the current model with JST's own exchange rates
                            (before the official-rate override for Japan)

    python scripts/rechain_global_bonds.py --baseline-jst-rates --reason "..."
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import build_global_bonds as glbond  # noqa: E402
import leveraged_2x  # noqa: E402
import model_rechain  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reason", required=True)
    baseline = parser.add_mutually_exclusive_group(required=True)
    baseline.add_argument("--baseline-ref")
    baseline.add_argument("--baseline-jst-rates", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def module_at(ref: str, root: Path):
    source = subprocess.run(["git", "show", f"{ref}:src/build_global_bonds.py"], cwd=root, check=True,
                            capture_output=True, text=True, encoding="utf-8").stdout
    directory = Path(tempfile.mkdtemp(prefix="glbond-baseline-"))
    path = directory / "baseline_build_global_bonds.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("baseline_build_global_bonds", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "rebuild_early_path"):
        raise SystemExit(f"{ref} has no rebuild_early_path; use another baseline")
    return module


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    stem = glbond.ASSET_ID
    rows = model_rechain.load(root, stem)
    blend_start = json.loads((root / "sources" / "manifests" / f"{stem}_build.json").read_text(encoding="utf-8"))["blend_start"]
    if args.baseline_ref:
        old_path = module_at(args.baseline_ref, root).rebuild_early_path(root, blend_start)
        baseline = f"model at {args.baseline_ref}"
    else:
        old_path = glbond.rebuild_early_path(root, blend_start, xrusd_overrides={})
        baseline = "current model with JST exchange rates"
    published = {row["Date"]: Decimal(row["Total Return"]) for row in rows[1:] if row["Quality Flag"] == glbond.EARLY_FLAG}
    drift = max(abs(published[day] - old_path[day]) for day in published)
    print(f"{stem}: baseline rebuild vs published model returns, max difference {drift}")
    if drift > Decimal("1e-7"):
        raise SystemExit("The baseline does not reproduce the published path; refusing to apply a delta")
    new_path = glbond.rebuild_early_path(root, blend_start)
    replacements = model_rechain.delta_replacements(rows, glbond.EARLY_FLAG, old_path, new_path)
    rebuilt = model_rechain.rechain(rows, replacements)
    changed_years = sorted({day[:4] for day in replacements})
    print(f"{stem}: {len(replacements)} model returns changed in {changed_years[:3]}...{changed_years[-3:]}")
    method = f"published return + (rebuilt path - rebuilt baseline path); baseline: {baseline}"
    outputs = {stem: (rebuilt, {"reason": args.reason, "segment_flag": glbond.EARLY_FLAG,
                                "rows_replaced": len(replacements), "method": method})}

    config = leveraged_2x.CONFIGS["global_bonds_2x"]
    leveraged = model_rechain.load(root, config.asset_id)
    shifts = model_rechain.leveraged_replacements(
        leveraged, [config.synth_flag], Decimal("2"), model_rechain.total_returns(rows), model_rechain.total_returns(rebuilt),
    )
    outputs[config.asset_id] = (model_rechain.rechain(leveraged, shifts), {
        "reason": args.reason, "segment_flag": config.synth_flag, "rows_replaced": len(shifts),
        "method": "return + 2 x change in global_bonds daily total return"})
    print(f"{config.asset_id}: {len(shifts)} model returns shifted by 2 x GLBOND change")

    if args.dry_run:
        print("Dry run: no files written")
        return
    for name, (dataset, note) in outputs.items():
        if model_rechain.write_if_changed(root, name, dataset, note):
            print(f"Wrote {name}")
        else:
            print(f"{name} unchanged")


if __name__ == "__main__":
    main()

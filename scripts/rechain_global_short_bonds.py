"""Re-chain GLSTBOND after a change to its direct daily model path.

The path is rebuilt twice from the cached static inputs (JST, BIS, OECD, MoF,
BoE and the processed STT): once with the model at a git revision (the
baseline) and once with the current code. Only the difference in gross return
is added to the published rows; the net return keeps each row's fee factor, so
the SHY/ISHG/BWZ blend and incidental source revisions stay out of the change.

    python scripts/rechain_global_short_bonds.py --baseline-ref HEAD --reason "..."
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

import build_global_short_term_bonds as glstbond  # noqa: E402
import model_rechain  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--baseline-ref", required=True)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def module_at(ref: str, root: Path):
    source = subprocess.run(["git", "show", f"{ref}:src/build_global_short_term_bonds.py"], cwd=root, check=True,
                            capture_output=True, text=True, encoding="utf-8").stdout
    directory = Path(tempfile.mkdtemp(prefix="glstbond-baseline-"))
    path = directory / "baseline_build_global_short_term_bonds.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("baseline_build_global_short_term_bonds", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "rebuild_early_path"):
        raise SystemExit(f"{ref} has no rebuild_early_path; use another baseline")
    return module


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    stem = glstbond.ASSET_ID
    rows = model_rechain.load(root, stem)
    blend_start = json.loads((root / "sources" / "manifests" / f"{stem}_build.json").read_text(encoding="utf-8"))["blend_start"]
    old_path = module_at(args.baseline_ref, root).rebuild_early_path(root, blend_start)
    published = {row["Date"]: Decimal(row["Price Return"]) for row in rows[1:] if row["Quality Flag"] == glstbond.EARLY_FLAG}
    drift = max(abs(published[day] - old_path[day]) for day in published)
    print(f"{stem}: baseline rebuild vs published model returns, max difference {drift}")
    if drift > Decimal("1e-7"):
        raise SystemExit("The baseline does not reproduce the published path; refusing to apply a delta")
    new_path = glstbond.rebuild_early_path(root, blend_start)
    replacements: model_rechain.Returns = {}
    for row in rows[1:]:
        if row["Quality Flag"] != glstbond.EARLY_FLAG:
            continue
        day = row["Date"]
        gross_old, net_old = Decimal(row["Price Return"]), Decimal(row["Total Return"])
        gross_new = gross_old + new_path[day] - old_path[day]
        if gross_new != gross_old:
            net_new = (Decimal("1") + gross_new) * (Decimal("1") + net_old) / (Decimal("1") + gross_old) - Decimal("1")
            replacements[day] = (gross_new, net_new)
    rebuilt = model_rechain.rechain(rows, replacements)
    print(f"{stem}: {len(replacements)} model returns changed")
    if args.dry_run:
        print("Dry run: no files written")
        return
    if model_rechain.write_if_changed(root, stem, rebuilt, {
            "reason": args.reason, "segment_flag": glstbond.EARLY_FLAG, "rows_replaced": len(replacements),
            "method": f"published gross return + (rebuilt path - path at {args.baseline_ref}); net keeps its fee factor"}):
        print(f"Wrote {stem}")


if __name__ == "__main__":
    main()

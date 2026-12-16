"""Re-chain published datasets after a model-derived segment is corrected.

A correction replaces the returns of the model rows only. Every other row keeps
its published `Price Return` and `Total Return` strings, and its levels are
re-compounded from the dataset's first level, so observed fund and index
segments move by a constant factor and keep their returns.

Datasets derived from a corrected base are repaired from the base's change in
daily total return, without refetching any source:

* daily-reset leveraged model rows: L * u - (L - 1) * financing - fee is linear
  in the base return u, so the new return is the old return plus
  L * (u_new - u_old);
* GLSTBOND model rows: the U.S. leg enters the gross basket return with its
  prior-year GDP weight w, so the gross return moves by w * (u_new - u_old) and
  the net return keeps its published fee factor.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable

try:
    from .incremental_update import checksum, read_rows, round_number, write_parquet, write_rows
except ImportError:  # direct script execution
    from incremental_update import checksum, read_rows, round_number, write_parquet, write_rows


Returns = dict[str, tuple[Decimal, Decimal]]


def total_returns(rows: list[dict[str, str]]) -> dict[str, Decimal]:
    """Published daily total returns by date; the first row has none."""
    return {row["Date"]: Decimal(row["Total Return"]) for row in rows if row["Total Return"].strip()}


def rechain(
    rows: list[dict[str, str]], replacements: Returns,
    relabels: dict[str, tuple[str, str, str]] | None = None,
) -> list[dict[str, str]]:
    """Replace model-row returns and re-compound every level from the first row.

    `relabels` maps dates to a new (Source, Quality Flag, Source Notes) for rows whose
    model definition changed.
    """
    relabels = relabels or {}
    if not rows:
        raise ValueError("No rows to re-chain")
    dates = [row["Date"] for row in rows]
    if dates != sorted(set(dates)):
        raise ValueError("Dates are unsorted or duplicated")
    unknown = set(replacements) - set(dates[1:])
    if unknown:
        raise ValueError(f"Replacement dates not in the dataset after its first row: {sorted(unknown)[:5]}")

    output = [dict(rows[0])]
    if rows[0]["Date"] in relabels:
        output[0]["Source"], output[0]["Quality Flag"], output[0]["Source Notes"] = relabels[rows[0]["Date"]]
    close = Decimal(rows[0]["Close"])
    adjusted = Decimal(rows[0]["Adj Close"])
    for row in rows[1:]:
        updated = dict(row)
        if row["Date"] in relabels:
            updated["Source"], updated["Quality Flag"], updated["Source Notes"] = relabels[row["Date"]]
        if row["Date"] in replacements:
            price_return, total_return = replacements[row["Date"]]
            updated["Price Return"] = round_number(price_return)
            updated["Total Return"] = round_number(total_return)
        close *= Decimal("1") + Decimal(updated["Price Return"])
        adjusted *= Decimal("1") + Decimal(updated["Total Return"])
        if close <= 0 or adjusted <= 0:
            raise ValueError(f"Non-positive level on {row['Date']}")
        updated["Close"] = round_number(close)
        updated["Adj Close"] = round_number(adjusted)
        output.append(updated)
    return output


def model_step_replacements(
    rows: list[dict[str, str]], flags: Iterable[str], levels: dict[str, dict[str, float | str]],
) -> Returns:
    """Returns of the rows carrying any of `flags`, taken from a rebuilt model level path."""
    flags = set(flags)
    model_dates = [row["Date"] for row in rows if row["Quality Flag"] in flags]
    if not model_dates or model_dates[0] != rows[0]["Date"]:
        raise ValueError(f"{sorted(flags)} rows must start the dataset")
    missing = [day for day in model_dates if day not in levels]
    if missing:
        raise ValueError(f"Rebuilt model lacks {len(missing)} published dates, first {missing[0]}")
    replacements: Returns = {}
    for previous, current in zip(model_dates, model_dates[1:]):
        before, after = levels[previous], levels[current]
        replacements[current] = (
            Decimal(str(after["Close"])) / Decimal(str(before["Close"])) - Decimal("1"),
            Decimal(str(after["Adj Close"])) / Decimal(str(before["Adj Close"])) - Decimal("1"),
        )
    return replacements


def leveraged_replacements(
    rows: list[dict[str, str]], model_flags: Iterable[str], leverage: Decimal,
    old_base: dict[str, Decimal], new_base: dict[str, Decimal],
) -> Returns:
    """Shift each daily-reset model return by L times the change in base return."""
    flags = set(model_flags)
    replacements: Returns = {}
    for row in rows[1:]:
        if row["Quality Flag"] not in flags or not row["Total Return"].strip():
            continue
        day = row["Date"]
        change = new_base.get(day, Decimal("0")) - old_base.get(day, Decimal("0"))
        if change == 0:
            continue
        price_return = Decimal(row["Price Return"]) + leverage * change
        total_return = Decimal(row["Total Return"]) + leverage * change
        replacements[day] = (price_return, total_return)
    return replacements


def basket_leg_replacements(
    rows: list[dict[str, str]], model_flag: str, weight_by_year: dict[int, Decimal],
    old_leg: dict[str, Decimal], new_leg: dict[str, Decimal],
) -> Returns:
    """Shift gross basket returns by the leg's weight; keep each row's net/gross fee factor."""
    replacements: Returns = {}
    for row in rows[1:]:
        if row["Quality Flag"] != model_flag:
            continue
        day = row["Date"]
        change = new_leg.get(day, Decimal("0")) - old_leg.get(day, Decimal("0"))
        if change == 0:
            continue
        weight = weight_by_year.get(int(day[:4]))
        if weight is None:
            raise ValueError(f"No leg weight for {day[:4]}")
        gross_old = Decimal(row["Price Return"])
        net_old = Decimal(row["Total Return"])
        gross_new = gross_old + weight * change
        net_new = (Decimal("1") + gross_new) * (Decimal("1") + net_old) / (Decimal("1") + gross_old) - Decimal("1")
        replacements[day] = (gross_new, net_new)
    return replacements


def delta_replacements(
    rows: list[dict[str, str]], model_flag: str,
    old_model: dict[str, Decimal], new_model: dict[str, Decimal],
) -> Returns:
    """Add a rebuilt model's change in daily return to both published return columns.

    Used where a model is re-run in full (for example GLBOND's JST-anchored path):
    only the difference caused by the corrected input is applied, so incidental
    source revisions elsewhere in the rebuild do not leak into published rows.
    """
    replacements: Returns = {}
    for row in rows[1:]:
        if row["Quality Flag"] != model_flag:
            continue
        day = row["Date"]
        if day not in old_model or day not in new_model:
            raise ValueError(f"Rebuilt model lacks {day}")
        change = new_model[day] - old_model[day]
        if change == 0:
            continue
        replacements[day] = (Decimal(row["Price Return"]) + change, Decimal(row["Total Return"]) + change)
    return replacements


def write_dataset(root: Path, stem: str, rows: list[dict[str, str]], note: dict) -> None:
    """Write CSV and Parquet together and record the re-chain in build metadata."""
    csv_path = root / "data" / "processed" / f"{stem}.csv"
    write_rows(csv_path, rows)
    write_parquet(csv_path, csv_path.with_suffix(".parquet"))
    manifest = root / "sources" / "manifests" / f"{stem}_build.json"
    metadata = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    metadata.update(
        row_count=len(rows),
        first_date=rows[0]["Date"],
        last_date=rows[-1]["Date"],
        csv_sha256=checksum(csv_path),
        quality_flags=sorted({row["Quality Flag"] for row in rows}),
    )
    if "parquet_sha256" in metadata:
        metadata["parquet_sha256"] = checksum(csv_path.with_suffix(".parquet"))
    history = metadata.get("model_rechains", [])
    history.append({"timestamp_utc": datetime.now(timezone.utc).isoformat(), **note})
    metadata["model_rechains"] = history
    manifest.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def write_if_changed(root: Path, stem: str, rows: list[dict[str, str]], note: dict) -> bool:
    """Write the dataset only when a row differs from the published file."""
    if rows == load(root, stem):
        return False
    write_dataset(root, stem, rows, note)
    return True


def load(root: Path, stem: str) -> list[dict[str, str]]:
    return read_rows(root / "data" / "processed" / f"{stem}.csv")

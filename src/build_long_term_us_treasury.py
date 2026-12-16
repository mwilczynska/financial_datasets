"""Build a Yahoo-compatible TLT-like long-term U.S. Treasury dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

try:
    from .treasury_model import flat_yield_discount, step_returns
    from .historical_sources import load_historical_source, read_json, source_record, validate_dated_rows, validate_yahoo_chart, write_json
except ImportError:  # direct script execution
    from treasury_model import flat_yield_discount, step_returns
    from historical_sources import load_historical_source, read_json, source_record, validate_dated_rows, validate_yahoo_chart, write_json


ASSET_ID = "long_term_us_treasury"
ASSET_NAME = "Long-Term U.S. Treasury / TLT-like Total Return"
# Base observation: the last trading day of 1969, so the 1970-01-02 return is captured.
START_DATE = date(1969, 12, 31)
FED_NOMINAL_YIELD_CURVE_URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
SYNTHETIC_MATURITY_YEARS = 25.0
VUSTX_SYMBOL = "VUSTX"
TLT_SYMBOL = "TLT"
TYX_SYMBOL = "^TYX"  # CBOE 30-year Treasury yield index; available from 1977-02-15
H15_PACKAGE_URL = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
H15_20Y_SERIES = "RIFLGFCY20_N.B"  # Federal Reserve H.15 20-year Treasury constant maturity, business day
TYX_START = "1977-02-15"
SOURCE = "Federal Reserve nominal yield curve; Yahoo ^TYX 30y yield; Yahoo Finance chart API (VUSTX and TLT adjusted close)"
YAHOO_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
PROJECT_COLUMNS = ["Price Return", "Total Return", "Source", "Quality Flag", "Source Notes"]
OUTPUT_COLUMNS = YAHOO_COLUMNS + PROJECT_COLUMNS
FED_SYNTHETIC_FLAG = "model_fed_yield_curve_25y_par_treasury_total_return"
VUSTX_FLAG = "observed_yahoo_vustx_long_treasury_total_return_proxy"
TLT_FLAG = "observed_yahoo_tlt_20_plus_treasury_total_return"
FED_SYNTHETIC_NOTES = (
    "Synthetic 25-year constant-maturity par Treasury model. Yield source hierarchy: (1) Fed SVENY25/SVENY30 "
    "zero yields when available (from Nov 1985); (2) Yahoo ^TYX observed 30-year par yield (from Feb 1977); "
    "(3) Federal Reserve H.15 20-year constant-maturity par yield (1970 to Feb 1977). Par yields are converted "
    "from bond-equivalent to continuous compounding. Adj Close includes coupon income; this is model-derived, "
    "not an observed fund or constituent-level index."
)
VUSTX_NOTES = (
    "Normalized index. Close compounds VUSTX close returns; Adj Close compounds VUSTX adjusted-close returns. "
    "Used as a long-term Treasury fund proxy before TLT has daily return history."
)
TLT_NOTES = (
    "Normalized index. Close compounds TLT close returns; Adj Close compounds TLT adjusted-close returns. "
    "Used for TLT-like 20+ year Treasury exposure after TLT daily return history begins."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end-date", default=date.today().isoformat(), help="Inclusive end date, YYYY-MM-DD.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--refresh-historical-sources", action="store_true", help="Refetch fixed Fed, VUSTX, and TYX history; retain valid caches if unavailable.")
    return parser.parse_args()


def unix_seconds(day: date) -> int:
    return int(datetime.combine(day, time.min, tzinfo=timezone.utc).timestamp())


def fetch_chart(symbol: str, end_date: date, start_date: date = START_DATE) -> dict:
    period1 = unix_seconds(start_date)
    period2 = unix_seconds(end_date + timedelta(days=1))
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?period1={period1}&period2={period2}&interval=1d&events=history&includeAdjustedClose=true"
    )
    response = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    payload = response.json()
    error = payload.get("chart", {}).get("error")
    if error:
        raise RuntimeError(f"Yahoo chart error for {symbol}: {error}")
    return payload


def fetch_fed_nominal_yield_curve() -> str:
    response = requests.get(FED_NOMINAL_YIELD_CURVE_URL, timeout=90, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    return response.text


def fetch_tyx_yields(end_date: date) -> dict[str, float]:
    """Fetch daily 30-year Treasury yield (^TYX) from Yahoo Finance. Returns {date_str: decimal_yield}."""
    payload = fetch_chart(TYX_SYMBOL, end_date)
    rows = chart_rows(payload)
    # ^TYX is quoted in percent (e.g., 7.50 means 7.50%), so divide by 100
    return {row["Date"]: float(row["Close"]) / 100.0 for row in rows if row["Close"] is not None}


def parse_fed_yield_curve_csv(text: str, end_date: date) -> list[dict[str, float | str]]:
    lines = text.splitlines()
    header_index = next(index for index, line in enumerate(lines) if line.startswith("Date,"))
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_index:])))
    rows: list[dict[str, float | str]] = []
    for row in reader:
        row_date = date.fromisoformat(row["Date"])
        if row_date < START_DATE or row_date > end_date:
            continue
        parsed: dict[str, float | str] = {"Date": row_date.isoformat()}
        for key in ["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"]:
            if row.get(key) and row[key] != "NA":
                parsed[key] = float(row[key])
        for maturity in range(1, 31):
            key = f"SVENY{maturity:02d}"
            if row.get(key) and row[key] != "NA":
                parsed[key] = float(row[key]) / 100.0
        if "BETA0" in parsed and "TAU1" in parsed:
            rows.append(parsed)
    return rows


def chart_rows(payload: dict) -> list[dict[str, float | int | str]]:
    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp") or []
    quote = result["indicators"]["quote"][0]
    adjclose = result.get("indicators", {}).get("adjclose", [{}])[0].get("adjclose", [])
    meta = result.get("meta", {})
    timezone_name = meta.get("exchangeTimezoneName", "America/New_York")
    try:
        exchange_tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        exchange_tz = timezone(timedelta(seconds=int(meta.get("gmtoffset", 0))))

    rows: list[dict[str, float | int | str]] = []
    for index, timestamp in enumerate(timestamps):
        close = quote.get("close", [None])[index]
        adjusted = adjclose[index] if index < len(adjclose) else close
        if close is None or adjusted is None:
            continue

        rows.append(
            {
                "Date": (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=timestamp)).astimezone(exchange_tz).date().isoformat(),
                "Close": float(close),
                "Adj Close": float(adjusted),
                "Volume": quote.get("volume", [None])[index],
            }
        )
    return rows


def round_float(value: float | None) -> str:
    if value is None:
        return ""
    return f"{float(value):.10f}".rstrip("0").rstrip(".")


def interpolated_zero_rate(curve: dict[str, float | str], maturity: float) -> float:
    if f"SVENY{int(round(maturity)):02d}" not in curve:
        return fitted_zero_rate(curve, maturity)
    if maturity <= 1:
        return float(curve["SVENY01"]) if "SVENY01" in curve else fitted_zero_rate(curve, maturity)
    if maturity >= 30:
        return float(curve["SVENY30"]) if "SVENY30" in curve else fitted_zero_rate(curve, maturity)
    lower = math.floor(maturity)
    upper = math.ceil(maturity)
    lower_key = f"SVENY{lower:02d}"
    upper_key = f"SVENY{upper:02d}"
    if lower_key not in curve or upper_key not in curve:
        return fitted_zero_rate(curve, maturity)
    lower_rate = float(curve[lower_key])
    upper_rate = float(curve[upper_key])
    if lower == upper:
        return lower_rate
    weight = maturity - lower
    return lower_rate + (upper_rate - lower_rate) * weight


def fitted_zero_rate(curve: dict[str, float | str], maturity: float) -> float:
    beta0 = float(curve["BETA0"])
    beta1 = float(curve["BETA1"])
    beta2 = float(curve["BETA2"])
    beta3 = float(curve.get("BETA3", 0.0))
    tau1 = float(curve["TAU1"])
    tau2 = float(curve.get("TAU2", -999.99))

    x1 = maturity / tau1
    factor1 = (1.0 - math.exp(-x1)) / x1
    factor2 = factor1 - math.exp(-x1)
    value = beta0 + beta1 * factor1 + beta2 * factor2
    if tau2 > 0 and beta3 != 0:
        x2 = maturity / tau2
        factor3 = (1.0 - math.exp(-x2)) / x2 - math.exp(-x2)
        value += beta3 * factor3
    return value / 100.0


def continuous_from_bond_equivalent(yield_rate: float) -> float:
    """Convert a semi-annual bond-equivalent par yield into a continuously compounded yield."""
    return 2.0 * math.log1p(yield_rate / 2.0)


def long_yield_candidates(
    day: str, curve: dict[str, float | str], tyx_by_date: dict[str, float],
    h15_20y: dict[str, float] | None = None,
) -> dict[str, float]:
    """
    Every long-end Treasury yield available on the day, continuously compounded, in priority order.

    1. `fed_long`: Fed pre-computed SVENY25 (else SVENY30) zero yield (available Nov 1985+).
    2. `tyx`: Yahoo ^TYX observed 30-year par yield (available Feb 1977+).
    3. `h15_20y`: Federal Reserve H.15 20-year constant-maturity par yield (daily from 1962),
       latest value within five days.
    4. `fed_10y`: Fed SVENY10, else the Svensson-fitted 10-year rate; used only where no
       longer yield exists.

    Observed par yields are quoted on a semi-annual bond-equivalent basis and are converted to
    continuous compounding. Before December 2026 the 1970-1977 input was the Fed 10-year yield,
    below the 20-30 year yields a TLT-like bond earns.
    """
    candidates: dict[str, float] = {}
    for key in ("SVENY25", "SVENY30"):
        val = curve.get(key)
        if val is not None and isinstance(val, float):
            candidates["fed_long"] = val
            break
    if day in tyx_by_date:
        candidates["tyx"] = continuous_from_bond_equivalent(tyx_by_date[day])
    if h15_20y:
        current = date.fromisoformat(day)
        for lag in range(6):
            key = (current - timedelta(days=lag)).isoformat()
            if key in h15_20y:
                candidates["h15_20y"] = continuous_from_bond_equivalent(h15_20y[key])
                break
    val = curve.get("SVENY10")
    candidates["fed_10y"] = val if val is not None and isinstance(val, float) else fitted_zero_rate(curve, 10.0)
    return candidates


def parse_h15_series(zip_bytes: bytes, series_name: str) -> dict[str, float]:
    """Daily observations (decimal yields) of one series in the H.15 SDMX package."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        text = archive.read("H15_data.xml").decode("utf-8")
    start = text.find(f'SERIES_NAME="{series_name}"')
    if start < 0:
        raise ValueError(f"H.15 package lacks {series_name}")
    end = text.find("</kf:Series>", start)
    values: dict[str, float] = {}
    for status, value, period in re.findall(r'OBS_STATUS="(\w+)" OBS_VALUE="([^"]+)" TIME_PERIOD="([0-9-]+)"', text[start:end]):
        if status == "A":
            values[period] = float(value) / 100.0
    return values


def load_h15_20y(raw_dir: Path, refresh: bool = False) -> tuple[dict[str, float], str, Path]:
    """Daily H.15 20-year constant-maturity yields, cached as a compact extracted CSV."""
    path = raw_dir / f"{ASSET_ID}_h15_20y_cmt.csv"

    def parse(text: str) -> dict[str, float]:
        return {row["Date"]: float(row["Yield"]) for row in csv.DictReader(io.StringIO(text))}

    def validate(text: str) -> None:
        validate_dated_rows(
            [{"Date": day, "Close": value} for day, value in sorted(parse(text).items()) if day <= "1977-02-14"],
            "1962-01-02", "1977-02-14", 3700,
        )

    def fetch() -> str:
        response = requests.get(H15_PACKAGE_URL, timeout=180, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        series = parse_h15_series(response.content, H15_20Y_SERIES)
        lines = ["Date,Yield"] + [f"{day},{value:.6f}" for day, value in sorted(series.items())]
        return "\n".join(lines) + "\n"

    text, mode = load_historical_source(
        path, lambda source: source.read_text(encoding="utf-8"),
        lambda target, value: target.write_text(value, encoding="utf-8"), validate, fetch, refresh=refresh,
    )
    return parse(text), mode, path


def build_fed_synthetic_rows(
    fed_rows: list[dict[str, float | str]],
    stop_before: str,
    tyx_by_date: dict[str, float] | None = None,
    h15_20y: dict[str, float] | None = None,
) -> dict[str, dict[str, float | str]]:
    if tyx_by_date is None:
        tyx_by_date = {}
    eligible = [row for row in fed_rows if str(row["Date"]) < stop_before]
    rows: dict[str, dict[str, float | str]] = {}
    previous_candidates: dict[str, float] | None = None
    previous_day = ""
    close_level = 100.0
    adjusted_level = 100.0
    for curve in eligible:
        day = str(curve["Date"])
        candidates = long_yield_candidates(day, curve, tyx_by_date, h15_20y)
        if previous_candidates is None:
            rows[day] = {"Date": day, "Close": close_level, "Adj Close": adjusted_level}
        else:
            # Each step uses the highest-priority series quoted on both days, so a change of
            # source never books the level gap between two series as a price move.
            source = next(key for key in candidates if key in previous_candidates)
            previous_yield, current_yield = previous_candidates[source], candidates[source]
            elapsed_days = (date.fromisoformat(day) - date.fromisoformat(previous_day)).days
            price_return, total_return = step_returns(
                flat_yield_discount(previous_yield),
                flat_yield_discount(current_yield),
                SYNTHETIC_MATURITY_YEARS,
                elapsed_days,
            )
            close_level *= 1.0 + price_return
            adjusted_level *= 1.0 + total_return
            rows[day] = {
                "Date": day,
                "Close": close_level,
                "Adj Close": adjusted_level,
            }
        previous_candidates = candidates
        previous_day = day
    return rows


def build_normalized_rows(
    fed_rows: list[dict[str, float | str]],
    vustx_rows: list[dict],
    tlt_rows: list[dict],
    tyx_by_date: dict[str, float] | None = None,
    h15_20y: dict[str, float] | None = None,
) -> list[dict[str, str]]:
    by_source = {
        VUSTX_SYMBOL: {row["Date"]: row for row in vustx_rows},
        TLT_SYMBOL: {row["Date"]: row for row in tlt_rows},
    }
    vustx_dates = sorted(by_source[VUSTX_SYMBOL])
    if len(vustx_dates) < 2:
        raise RuntimeError("VUSTX history is too short to splice")
    vustx_return_start = vustx_dates[1]
    by_source["FED25Y"] = build_fed_synthetic_rows(fed_rows, vustx_return_start, tyx_by_date or {}, h15_20y)
    tlt_dates = sorted(by_source[TLT_SYMBOL])
    if len(tlt_dates) < 2:
        raise RuntimeError("TLT history is too short to splice")
    tlt_return_start = tlt_dates[1]

    dates = sorted(
        set(by_source["FED25Y"])
        | {day for day in by_source[VUSTX_SYMBOL] if vustx_return_start <= day < tlt_return_start}
        | {day for day in by_source[TLT_SYMBOL] if day >= tlt_return_start}
    )
    rows: list[dict[str, str]] = []
    close_index = 100.0
    adjusted_index = 100.0
    previous_source_row: dict | None = None
    previous_source_symbol: str | None = None

    for day in dates:
        if day >= tlt_return_start and day in by_source[TLT_SYMBOL]:
            source_symbol = TLT_SYMBOL
        elif day >= vustx_return_start and day in by_source[VUSTX_SYMBOL]:
            source_symbol = VUSTX_SYMBOL
        else:
            source_symbol = "FED25Y"
        current = by_source[source_symbol].get(day)
        if current is None:
            continue

        if previous_source_row is None:
            price_return = None
            total_return = None
        elif previous_source_symbol == source_symbol:
            price_return = float(current["Close"]) / float(previous_source_row["Close"]) - 1
            total_return = float(current["Adj Close"]) / float(previous_source_row["Adj Close"]) - 1
            close_index *= 1 + price_return
            adjusted_index *= 1 + total_return
        else:
            prior_in_new_source = by_source[source_symbol].get(previous_source_row["Date"])
            if prior_in_new_source is None:
                raise RuntimeError(f"No overlap row for source switch on {day}")
            price_return = float(current["Close"]) / float(prior_in_new_source["Close"]) - 1
            total_return = float(current["Adj Close"]) / float(prior_in_new_source["Adj Close"]) - 1
            close_index *= 1 + price_return
            adjusted_index *= 1 + total_return

        if source_symbol == TLT_SYMBOL:
            flag = TLT_FLAG
            notes = TLT_NOTES
            source_label = "Yahoo Finance chart API (TLT)"
        elif source_symbol == VUSTX_SYMBOL:
            flag = VUSTX_FLAG
            notes = VUSTX_NOTES
            source_label = "Yahoo Finance chart API (VUSTX)"
        else:
            flag = FED_SYNTHETIC_FLAG
            notes = FED_SYNTHETIC_NOTES
            source_label = "Federal Reserve nominal yield curve model"
        rows.append(
            {
                "Date": day,
                "Open": "",
                "High": "",
                "Low": "",
                "Close": round_float(close_index),
                "Adj Close": round_float(adjusted_index),
                "Volume": "",
                "Price Return": "" if price_return is None else round_float(price_return),
                "Total Return": "" if total_return is None else round_float(total_return),
                "Source": source_label,
                "Quality Flag": flag,
                "Source Notes": notes,
            }
        )
        previous_source_row = current
        previous_source_symbol = source_symbol

    return rows


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_parquet_if_available(csv_path: Path, parquet_path: Path) -> bool:
    try:
        import pandas as pd
    except ImportError:
        return False
    try:
        frame = pd.read_csv(csv_path, parse_dates=["Date"])
        frame.to_parquet(parquet_path, index=False)
    except (ImportError, ModuleNotFoundError):
        return False
    return True


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_build_metadata(path: Path, rows: list[dict[str, str]], csv_path: Path, parquet_written: bool, historical_sources: dict | None = None) -> None:
    metadata = {
        "asset_id": ASSET_ID,
        "asset_name": ASSET_NAME,
        "source": SOURCE,
        "build_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "row_count": len(rows),
        "first_date": rows[0]["Date"] if rows else None,
        "last_date": rows[-1]["Date"] if rows else None,
        "csv_path": csv_path.relative_to(path.parent.parent.parent).as_posix(),
        "csv_sha256": checksum(csv_path),
        "parquet_written": parquet_written,
        "quality_flags": sorted({row["Quality Flag"] for row in rows}),
        "historical_sources": historical_sources or {},
        "notes": (
            "TLT-like long Treasury total-return proxy. Federal Reserve nominal yield curves are used for a "
            "synthetic 25-year par Treasury segment before VUSTX; VUSTX is used before TLT daily history is available."
        ),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def load_fed_curve(raw_dir: Path, refresh: bool = False) -> tuple[str, str, Path]:
    """Return the validated Fed nominal curve CSV, its cache mode and cache path."""
    fed_path = raw_dir / f"{ASSET_ID}_fed_nominal_yield_curve.csv"
    fed_csv, fed_mode = load_historical_source(
        fed_path,
        lambda path: path.read_text(encoding="utf-8"),
        lambda path, value: path.write_text(value, encoding="utf-8"),
        lambda value: validate_dated_rows(
            parse_fed_yield_curve_csv(value, date(1986, 5, 19)),
            "1969-12-31", "1986-05-19", 4000, value_columns=(),
        ),
        fetch_fed_nominal_yield_curve,
        refresh=refresh,
    )
    return fed_csv, fed_mode, fed_path


def load_tyx_yields(raw_dir: Path, end_date: date, refresh: bool = False) -> tuple[dict[str, float], str, Path]:
    """Return validated daily ^TYX yields, their cache mode and cache path."""
    tyx_path = raw_dir / f"{ASSET_ID}_yahoo_tyx_chart.json"
    tyx_by_date, tyx_mode = load_historical_source(
        tyx_path, read_json, write_json,
        lambda value: validate_dated_rows(
            [{"Date": day, "Close": level} for day, level in sorted(value.items())],
            "1977-02-15", "1986-05-19", 2200,
        ),
        lambda: fetch_tyx_yields(end_date),
        refresh=refresh,
    )
    return tyx_by_date, tyx_mode, tyx_path


MODEL_FLAGS = (FED_SYNTHETIC_FLAG,)
MODEL_LABELS = {FED_SYNTHETIC_FLAG: ("Federal Reserve nominal yield curve model", FED_SYNTHETIC_NOTES)}


def rebuild_model_levels(raw_dir: Path, stop_before: str, refresh: bool = False) -> tuple[dict, dict]:
    """Model levels before `stop_before` from cached inputs, with the sources used."""
    fed_csv, fed_mode, fed_path = load_fed_curve(raw_dir, refresh)
    tyx_by_date, tyx_mode, tyx_path = load_tyx_yields(raw_dir, date.fromisoformat(stop_before), refresh)
    h15_20y, h15_mode, h15_path = load_h15_20y(raw_dir, refresh)
    levels = build_fed_synthetic_rows(
        parse_fed_yield_curve_csv(fed_csv, date.fromisoformat(stop_before)), stop_before, tyx_by_date, h15_20y,
    )
    return levels, {"fed_nominal_yield_curve": source_record(fed_path, fed_mode), "^TYX": source_record(tyx_path, tyx_mode),
                    "h15_20y_cmt": source_record(h15_path, h15_mode)}


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    end_date = date.fromisoformat(args.end_date)
    raw_dir = root / "sources" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    fed_csv, fed_mode, fed_path = load_fed_curve(raw_dir, args.refresh_historical_sources)
    vustx_path = raw_dir / f"{ASSET_ID}_yahoo_vustx_chart.json"
    vustx_payload, vustx_mode = load_historical_source(
        vustx_path, read_json, write_json,
        lambda value: validate_yahoo_chart(value, VUSTX_SYMBOL, chart_rows, "1986-05-19", "2002-07-30", 4000),
        lambda: fetch_chart(VUSTX_SYMBOL, end_date),
        refresh=args.refresh_historical_sources,
    )
    tlt_payload = fetch_chart(TLT_SYMBOL, end_date)
    tyx_by_date, tyx_mode, tyx_path = load_tyx_yields(raw_dir, end_date, args.refresh_historical_sources)
    h15_20y, h15_mode, h15_path = load_h15_20y(raw_dir, args.refresh_historical_sources)
    (raw_dir / f"{ASSET_ID}_yahoo_tlt_chart.json").write_text(json.dumps(tlt_payload), encoding="utf-8")

    rows = build_normalized_rows(
        parse_fed_yield_curve_csv(fed_csv, end_date),
        chart_rows(vustx_payload),
        chart_rows(tlt_payload),
        tyx_by_date,
        h15_20y,
    )
    if not rows:
        raise RuntimeError("No long-term Treasury rows generated")

    interim_csv = root / "data" / "interim" / f"{ASSET_ID}.csv"
    processed_csv = root / "data" / "processed" / f"{ASSET_ID}.csv"
    processed_parquet = root / "data" / "processed" / f"{ASSET_ID}.parquet"

    write_csv(interim_csv, rows)
    write_csv(processed_csv, rows)
    parquet_written = write_parquet_if_available(processed_csv, processed_parquet)
    write_build_metadata(
        root / "sources" / "manifests" / f"{ASSET_ID}_build.json", rows, processed_csv, parquet_written,
        {"fed_nominal_yield_curve": source_record(fed_path, fed_mode),
         VUSTX_SYMBOL: source_record(vustx_path, vustx_mode),
         TYX_SYMBOL: source_record(tyx_path, tyx_mode),
         "h15_20y_cmt": source_record(h15_path, h15_mode)},
    )

    print(f"Wrote {len(rows)} rows to {processed_csv}")
    print(f"First date: {rows[0]['Date']}; last date: {rows[-1]['Date']}")
    if parquet_written:
        print(f"Wrote Parquet to {processed_parquet}")
    else:
        print("Parquet not written because pandas/pyarrow is unavailable")


if __name__ == "__main__":
    main()

"""Build a Yahoo-compatible IEF-like intermediate-term U.S. Treasury dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

try:
    from .treasury_model import step_returns, zero_curve_discount
    from .historical_sources import load_historical_source, read_json, source_record, validate_dated_rows, validate_yahoo_chart, write_json
except ImportError:  # direct script execution
    from treasury_model import step_returns, zero_curve_discount
    from historical_sources import load_historical_source, read_json, source_record, validate_dated_rows, validate_yahoo_chart, write_json


ASSET_ID = "intermediate_term_us_treasury"
ASSET_NAME = "Intermediate-Term U.S. Treasury / IEF-like Total Return"
# Base observation: the last trading day of 1969, so the 1970-01-02 return is captured.
START_DATE = date(1969, 12, 31)
FED_NOMINAL_YIELD_CURVE_URL = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
# 8.5-year maturity approximates the midpoint of the IEF 7-10 year target maturity band.
SYNTHETIC_MATURITY_YEARS = 8.5
VFITX_SYMBOL = "VFITX"
IEF_SYMBOL = "IEF"
SOURCE = "Federal Reserve nominal yield curve; Yahoo Finance chart API (VFITX and IEF adjusted close)"
YAHOO_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
PROJECT_COLUMNS = ["Price Return", "Total Return", "Source", "Quality Flag", "Source Notes"]
OUTPUT_COLUMNS = YAHOO_COLUMNS + PROJECT_COLUMNS
FED_SYNTHETIC_FLAG = "model_fed_yield_curve_8pt5y_par_treasury_total_return"
VFITX_FLAG = "observed_yahoo_vfitx_intermediate_treasury_total_return_proxy"
IEF_FLAG = "observed_yahoo_ief_7_10_treasury_total_return"
FED_SYNTHETIC_NOTES = (
    "Synthetic 8.5-year constant-maturity par Treasury model using Federal Reserve nominal zero curves. "
    "Adj Close includes coupon carry; this is model-derived, not an observed fund or constituent-level index."
)
# GSW publishes 8-10 year zero yields from this date; before it an 8.5-year yield is an
# extrapolation of the fitted curve beyond the bonds it was estimated on.
FIRST_PUBLISHED_8Y = "1971-08-16"
MCCULLOCH_KWON_ZERO_URL = "https://www.asc.ohio-state.edu/mcculloch.2/ts/mcckwon/zeroyld1"
MK_ANCHORED_FLAG = "model_fed_yield_curve_8pt5y_par_month_end_anchored_to_mcculloch_kwon"
EXTRAPOLATED_FLAG = "model_fed_yield_curve_8pt5y_par_extrapolated_beyond_published_maturities"
MODEL_FLAGS = (MK_ANCHORED_FLAG, EXTRAPOLATED_FLAG, FED_SYNTHETIC_FLAG)
MODEL_SOURCE = "Federal Reserve nominal yield curve model"
MK_ANCHORED_SOURCE = "Federal Reserve nominal yield curve model; McCulloch-Kwon month-end zero curves"
MK_ANCHORED_NOTES = (
    "Synthetic 8.5-year constant-maturity par Treasury, 1970-01 to 1971-07, when the Fed curve publishes no "
    "yield beyond 7 years. Each month compounds to an 8.5-year par bond priced on McCulloch-Kwon month-end zero "
    "curves (fitted on actual long bonds; McCulloch and Kwon 1993, Ohio State working paper 93-6); days follow "
    "the extrapolated Fed curve. Model-derived."
)
EXTRAPOLATED_NOTES = (
    "Synthetic 8.5-year constant-maturity par Treasury on the Fed curve extrapolated beyond its longest published "
    "maturity (7 years) for 1971-08-02 to 1971-08-13, after the last McCulloch-Kwon anchored month-end and before "
    "the curve publishes 8-10 year yields. Model-derived."
)
VFITX_NOTES = (
    "Normalized index. Close compounds VFITX close returns; Adj Close compounds VFITX adjusted-close returns. "
    "Used as an intermediate-term Treasury fund proxy before IEF has daily return history."
)
IEF_NOTES = (
    "Normalized index. Close compounds IEF close returns; Adj Close compounds IEF adjusted-close returns. "
    "Used for IEF-like 7-10 year Treasury exposure after IEF daily return history begins."
)


MODEL_LABELS = {
    MK_ANCHORED_FLAG: (MK_ANCHORED_SOURCE, MK_ANCHORED_NOTES),
    EXTRAPOLATED_FLAG: (MODEL_SOURCE, EXTRAPOLATED_NOTES),
    FED_SYNTHETIC_FLAG: (MODEL_SOURCE, FED_SYNTHETIC_NOTES),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end-date", default=date.today().isoformat(), help="Inclusive end date, YYYY-MM-DD.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--refresh-historical-sources", action="store_true", help="Refetch fixed Fed and VFITX history; retain valid caches if unavailable.")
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


def parse_fed_yield_curve_csv(text: str, end_date: date, start_date: date = START_DATE) -> list[dict[str, float | str]]:
    lines = text.splitlines()
    header_index = next(index for index, line in enumerate(lines) if line.startswith("Date,"))
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_index:])))
    rows: list[dict[str, float | str]] = []
    for row in reader:
        row_date = date.fromisoformat(row["Date"])
        if row_date < start_date or row_date > end_date:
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


def parse_mcculloch_kwon_zero(text: str) -> dict[str, list[tuple[float, float]]]:
    """Month-end zero yields (decimal, continuously compounded) by YYYY-MM from a zeroyld file."""
    tokens = [line.split() for line in text.splitlines() if line.strip()]
    maturities: list[float] = []
    index = 1
    while len(maturities) < 56:
        maturities += [float(value) for value in tokens[index]]
        index += 1
    curves: dict[str, list[tuple[float, float]]] = {}
    while index < len(tokens):
        head = tokens[index]
        index += 1
        if len(head) != 6:
            continue
        year, month, count = int(float(head[0])), int(float(head[1])), int(float(head[2]))
        values: list[float] = []
        while len(values) < count and index < len(tokens):
            values += [float(value) for value in tokens[index]]
            index += 1
        curves[f"{year:04d}-{month:02d}"] = [(maturity, value / 100.0) for maturity, value in zip(maturities, values)]
    return curves


def load_mcculloch_kwon(raw_dir: Path, refresh: bool = False) -> tuple[dict[str, list[tuple[float, float]]], str, Path]:
    """McCulloch-Kwon month-end zero curves; the file covers 1946-12 to 1985-08."""
    path = raw_dir / f"{ASSET_ID}_mcculloch_kwon_zeroyld1.txt"

    def validate(text: str) -> None:
        curves = parse_mcculloch_kwon_zero(text)
        for month in ("1969-12", "1970-06", "1971-07"):
            points = curves.get(month, [])
            if not points or max(maturity for maturity, _ in points) < SYNTHETIC_MATURITY_YEARS + 1:
                raise ValueError(f"McCulloch-Kwon zero curve lacks {month} beyond 9 years")

    def fetch() -> str:
        response = requests.get(MCCULLOCH_KWON_ZERO_URL, timeout=90, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        return response.text

    text, mode = load_historical_source(
        path, lambda source: source.read_text(encoding="utf-8"),
        lambda target, value: target.write_text(value, encoding="utf-8"), validate, fetch, refresh=refresh,
    )
    return parse_mcculloch_kwon_zero(text), mode, path


def mcculloch_kwon_zero_rate(points: list[tuple[float, float]], maturity: float) -> float:
    """Linear interpolation in maturity; flat beyond the first and last published maturity."""
    if maturity <= points[0][0]:
        return points[0][1]
    for (lower, low_rate), (upper, high_rate) in zip(points, points[1:]):
        if maturity <= upper:
            return low_rate + (high_rate - low_rate) * (maturity - lower) / (upper - lower)
    return points[-1][1]


def anchor_to_mcculloch_kwon(
    levels: dict[str, dict[str, float | str]],
    curves: dict[str, list[tuple[float, float]]],
    gsw_base_return: tuple[float, float],
) -> dict[str, dict[str, float | str]]:
    """Make each month before FIRST_PUBLISHED_8Y compound to a McCulloch-Kwon par-bond return.

    The Fed-curve daily returns of the month keep their shape through a constant log overlay
    (price and total return separately). The first month's McCulloch-Kwon return runs from the
    previous month-end, so the Fed-curve return from that day to the dataset's first date
    (`gsw_base_return`) is removed from its target.
    """
    dates = sorted(levels)
    returns: dict[str, list[float]] = {}
    for previous, current in zip(dates, dates[1:]):
        returns[current] = [
            float(levels[current]["Close"]) / float(levels[previous]["Close"]) - 1.0,
            float(levels[current]["Adj Close"]) / float(levels[previous]["Adj Close"]) - 1.0,
        ]
    flags = {day: FED_SYNTHETIC_FLAG for day in dates}
    months = sorted({day[:7] for day in dates})
    month_end: dict[str, str] = {month: max(day for day in dates if day[:7] == month) for month in months}
    for position, month in enumerate(months):
        days = [day for day in dates if day[:7] == month]
        previous_month = f"{int(month[:4]) - 1}-12" if month[5:] == "01" else f"{month[:4]}-{int(month[5:]) - 1:02d}"
        if days[-1] >= FIRST_PUBLISHED_8Y or month not in curves or previous_month not in curves:
            for day in days:
                if day < FIRST_PUBLISHED_8Y:
                    flags[day] = EXTRAPOLATED_FLAG
            continue
        if position == 0:
            start_day = date.fromisoformat(days[0]).replace(day=1) - timedelta(days=1)
            while start_day.weekday() >= 5:
                start_day -= timedelta(days=1)
            start = start_day.isoformat()
        else:
            start = month_end[months[position - 1]]
        elapsed = (date.fromisoformat(days[-1]) - date.fromisoformat(start)).days
        target = step_returns(
            zero_curve_discount(lambda maturity, c=curves[previous_month]: mcculloch_kwon_zero_rate(c, maturity)),
            zero_curve_discount(lambda maturity, c=curves[month]: mcculloch_kwon_zero_rate(c, maturity)),
            SYNTHETIC_MATURITY_YEARS, elapsed,
        )
        if position == 0:
            target = tuple((1.0 + value) / (1.0 + base) - 1.0 for value, base in zip(target, gsw_base_return))
        stepped = [day for day in days if day in returns]
        if not stepped:
            for day in days:
                flags[day] = MK_ANCHORED_FLAG
            continue
        for column in (0, 1):
            path = sum(math.log1p(returns[day][column]) for day in stepped)
            overlay = (math.log1p(target[column]) - path) / len(stepped)
            for day in stepped:
                returns[day][column] = (1.0 + returns[day][column]) * math.exp(overlay) - 1.0
        for day in days:
            flags[day] = MK_ANCHORED_FLAG
    anchored: dict[str, dict[str, float | str]] = {}
    close = float(levels[dates[0]]["Close"])
    adjusted = float(levels[dates[0]]["Adj Close"])
    for day in dates:
        if day in returns:
            close *= 1.0 + returns[day][0]
            adjusted *= 1.0 + returns[day][1]
        anchored[day] = {"Date": day, "Close": close, "Adj Close": adjusted, "Quality Flag": flags[day]}
    return anchored


def build_fed_synthetic_rows(
    fed_rows: list[dict[str, float | str]],
    stop_before: str,
    mcculloch_kwon: dict[str, list[tuple[float, float]]] | None = None,
    base_curve: dict[str, float | str] | None = None,
) -> dict[str, dict[str, float | str]]:
    """Fed-curve model levels; with McCulloch-Kwon curves, months before FIRST_PUBLISHED_8Y are anchored.

    `base_curve` is the last Fed curve before the first model date (1969-12-31).
    """
    levels = _build_fed_levels(fed_rows, stop_before)
    if mcculloch_kwon is None:
        return levels
    if base_curve is None:
        raise ValueError("Anchoring needs the Fed curve on the month-end before the first model date")
    first = next(row for row in fed_rows if str(row["Date"]) == min(levels))
    elapsed = (date.fromisoformat(str(first["Date"])) - date.fromisoformat(str(base_curve["Date"]))).days
    base_return = step_returns(
        zero_curve_discount(lambda maturity, c=base_curve: interpolated_zero_rate(c, maturity)),
        zero_curve_discount(lambda maturity, c=first: interpolated_zero_rate(c, maturity)),
        SYNTHETIC_MATURITY_YEARS, elapsed,
    )
    return anchor_to_mcculloch_kwon(levels, mcculloch_kwon, base_return)


def _build_fed_levels(fed_rows: list[dict[str, float | str]], stop_before: str) -> dict[str, dict[str, float | str]]:
    eligible = [row for row in fed_rows if str(row["Date"]) < stop_before]
    rows: dict[str, dict[str, float | str]] = {}
    previous_curve: dict[str, float | str] | None = None
    close_level = 100.0
    adjusted_level = 100.0
    for curve in eligible:
        day = str(curve["Date"])
        if previous_curve is None:
            rows[day] = {"Date": day, "Close": close_level, "Adj Close": adjusted_level}
        else:
            elapsed_days = (date.fromisoformat(day) - date.fromisoformat(str(previous_curve["Date"]))).days
            price_return, total_return = step_returns(
                zero_curve_discount(lambda maturity, c=previous_curve: interpolated_zero_rate(c, maturity)),
                zero_curve_discount(lambda maturity, c=curve: interpolated_zero_rate(c, maturity)),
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
        previous_curve = curve
    return rows


def build_normalized_rows(
    fed_rows: list[dict[str, float | str]],
    vfitx_rows: list[dict],
    ief_rows: list[dict],
    mcculloch_kwon: dict[str, list[tuple[float, float]]] | None = None,
    base_curve: dict[str, float | str] | None = None,
) -> list[dict[str, str]]:
    by_source = {
        VFITX_SYMBOL: {row["Date"]: row for row in vfitx_rows},
        IEF_SYMBOL: {row["Date"]: row for row in ief_rows},
    }
    vfitx_dates = sorted(by_source[VFITX_SYMBOL])
    if len(vfitx_dates) < 2:
        raise RuntimeError("VFITX history is too short to splice")
    vfitx_return_start = vfitx_dates[1]
    by_source["FED8PT5Y"] = build_fed_synthetic_rows(fed_rows, vfitx_return_start, mcculloch_kwon, base_curve)
    ief_dates = sorted(by_source[IEF_SYMBOL])
    if len(ief_dates) < 2:
        raise RuntimeError("IEF history is too short to splice")
    ief_return_start = ief_dates[1]

    dates = sorted(
        set(by_source["FED8PT5Y"])
        | {day for day in by_source[VFITX_SYMBOL] if vfitx_return_start <= day < ief_return_start}
        | {day for day in by_source[IEF_SYMBOL] if day >= ief_return_start}
    )
    rows: list[dict[str, str]] = []
    close_index = 100.0
    adjusted_index = 100.0
    previous_source_row: dict | None = None
    previous_source_symbol: str | None = None

    for day in dates:
        if day >= ief_return_start and day in by_source[IEF_SYMBOL]:
            source_symbol = IEF_SYMBOL
        elif day >= vfitx_return_start and day in by_source[VFITX_SYMBOL]:
            source_symbol = VFITX_SYMBOL
        else:
            source_symbol = "FED8PT5Y"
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

        if source_symbol == IEF_SYMBOL:
            flag = IEF_FLAG
            notes = IEF_NOTES
            source_label = "Yahoo Finance chart API (IEF)"
        elif source_symbol == VFITX_SYMBOL:
            flag = VFITX_FLAG
            notes = VFITX_NOTES
            source_label = "Yahoo Finance chart API (VFITX)"
        else:
            flag = str(current.get("Quality Flag", FED_SYNTHETIC_FLAG))
            source_label, notes = MODEL_LABELS[flag]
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
            "IEF-like intermediate Treasury total-return proxy. Federal Reserve nominal yield curves are used for a "
            "synthetic 8.5-year par Treasury segment before VFITX; VFITX is used before IEF daily history is available."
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
            parse_fed_yield_curve_csv(value, date(1991, 10, 28)),
            "1969-12-31", "1991-10-28", 5000, value_columns=(),
        ),
        fetch_fed_nominal_yield_curve,
        refresh=refresh,
    )
    return fed_csv, fed_mode, fed_path


def base_fed_curve(fed_csv: str) -> dict[str, float | str]:
    """The last Fed curve before START_DATE (1969-12-31)."""
    return parse_fed_yield_curve_csv(fed_csv, START_DATE - timedelta(days=1), START_DATE - timedelta(days=10))[-1]


def rebuild_model_levels(raw_dir: Path, stop_before: str, refresh: bool = False) -> tuple[dict, dict]:
    """Model levels before `stop_before` from cached inputs, with the sources used."""
    fed_csv, fed_mode, fed_path = load_fed_curve(raw_dir, refresh)
    mcculloch_kwon, mk_mode, mk_path = load_mcculloch_kwon(raw_dir, refresh)
    levels = build_fed_synthetic_rows(
        parse_fed_yield_curve_csv(fed_csv, date.fromisoformat(stop_before)), stop_before,
        mcculloch_kwon, base_fed_curve(fed_csv),
    )
    return levels, {"fed_nominal_yield_curve": source_record(fed_path, fed_mode),
                    "mcculloch_kwon_zero_curves": source_record(mk_path, mk_mode)}


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    end_date = date.fromisoformat(args.end_date)
    raw_dir = root / "sources" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    fed_csv, fed_mode, fed_path = load_fed_curve(raw_dir, args.refresh_historical_sources)
    vfitx_path = raw_dir / f"{ASSET_ID}_yahoo_vfitx_chart.json"
    vfitx_payload, vfitx_mode = load_historical_source(
        vfitx_path, read_json, write_json,
        lambda value: validate_yahoo_chart(value, VFITX_SYMBOL, chart_rows, "1991-10-28", "2002-07-30", 2600),
        lambda: fetch_chart(VFITX_SYMBOL, end_date),
        refresh=args.refresh_historical_sources,
    )
    ief_payload = fetch_chart(IEF_SYMBOL, end_date)
    (raw_dir / f"{ASSET_ID}_yahoo_ief_chart.json").write_text(json.dumps(ief_payload), encoding="utf-8")

    mcculloch_kwon, mk_mode, mk_path = load_mcculloch_kwon(raw_dir, args.refresh_historical_sources)
    rows = build_normalized_rows(
        parse_fed_yield_curve_csv(fed_csv, end_date),
        chart_rows(vfitx_payload),
        chart_rows(ief_payload),
        mcculloch_kwon,
        base_fed_curve(fed_csv),
    )
    if not rows:
        raise RuntimeError("No intermediate-term Treasury rows generated")

    interim_csv = root / "data" / "interim" / f"{ASSET_ID}.csv"
    processed_csv = root / "data" / "processed" / f"{ASSET_ID}.csv"
    processed_parquet = root / "data" / "processed" / f"{ASSET_ID}.parquet"

    write_csv(interim_csv, rows)
    write_csv(processed_csv, rows)
    parquet_written = write_parquet_if_available(processed_csv, processed_parquet)
    write_build_metadata(
        root / "sources" / "manifests" / f"{ASSET_ID}_build.json", rows, processed_csv, parquet_written,
        {"fed_nominal_yield_curve": source_record(fed_path, fed_mode),
         "mcculloch_kwon_zero_curves": source_record(mk_path, mk_mode),
         VFITX_SYMBOL: source_record(vfitx_path, vfitx_mode)},
    )

    print(f"Wrote {len(rows)} rows to {processed_csv}")
    print(f"First date: {rows[0]['Date']}; last date: {rows[-1]['Date']}")
    if parquet_written:
        print(f"Wrote Parquet to {processed_parquet}")
    else:
        print("Parquet not written because pandas/pyarrow is unavailable")


if __name__ == "__main__":
    main()

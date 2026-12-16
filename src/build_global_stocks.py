"""Build a long-horizon global all-world stock total-return proxy dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, getcontext
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

try:
    from .build_global_bonds import JST_URL, cached_binary, fetch_bis_fx, parse_jst_rows
    from .historical_sources import load_historical_source, source_record, validate_dated_rows
except ImportError:  # direct script execution
    from build_global_bonds import JST_URL, cached_binary, fetch_bis_fx, parse_jst_rows
    from historical_sources import load_historical_source, source_record, validate_dated_rows

getcontext().prec = 40

ASSET_ID = "global_stocks"
ASSET_NAME = "Global All-World Stocks Total-Return Proxy"
ALIAS = "GLSTOCK"

# Base observation: the last trading day of 1969, so the 1970-01-02 return is captured.
START_DATE = date(1969, 12, 31)
KEN_FRENCH_DEVELOPED_DAILY_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Developed_3_Factors_Daily_CSV.zip"
)
KEN_FRENCH_ZIP_NAME = "Developed_3_Factors_Daily_CSV.zip"
KEN_FRENCH_CSV_NAME = "Developed_3_Factors_Daily.csv"
VT_SYMBOL = "VT"
VT_FETCH_START = date(2008, 1, 1)

YAHOO_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
PROJECT_COLUMNS = ["Price Return", "Total Return", "Source", "Quality Flag", "Source Notes"]
OUTPUT_COLUMNS = YAHOO_COLUMNS + PROJECT_COLUMNS

MSCI_ANNUAL_SCALED_FLAG = "model_msci_world_annual_anchored_us_daily_exus_monthly_path"
GLOBAL_PATH_GAP_FLAG = "model_us_daily_exus_monthly_path_gap_until_ff_developed_daily"
# Flags used before December 2026, when the early path was U.S.-only.
LEGACY_EARLY_FLAGS = (
    "model_msci_world_annual_return_scaled_uslcap_daily_proxy",
    "model_uslcap_daily_proxy_gap_until_ff_developed_daily",
)
FF_DEVELOPED_FLAG = "observed_fama_french_developed_market_total_return"
VT_FLAG = "observed_vt_etf_adjusted_total_return"

MSCI_ANNUAL_SOURCE = (
    "MSCI World gross annual total returns; USLCAP daily path; OECD share prices, BIS FX and JST dividend yields "
    "and GDP weights for the ex-U.S. monthly path"
)
GLOBAL_PATH_GAP_SOURCE = "USLCAP daily path; OECD share prices, BIS FX and JST dividend yields and GDP weights"
FF_DEVELOPED_SOURCE = "Kenneth French Data Library Developed 3 Factors Daily"
VT_SOURCE = "Yahoo Finance chart API (VT adjusted-close total return)"

MSCI_ANNUAL_NOTES = (
    "1970-1989 model segment. Each month compounds to a GDP-weighted blend of USLCAP and a 15-country "
    "ex-U.S. USD return (OECD share prices, month-end BIS FX, JST dividend yield); USLCAP daily returns give "
    "the within-month path, and a constant calendar-year log overlay makes each year match published MSCI "
    "World gross annual total return. Model-derived; not observed daily global index history."
)
GLOBAL_PATH_GAP_NOTES = (
    "1990 pre-Fama/French gap fill. Each month compounds to the GDP-weighted U.S. plus ex-U.S. blend; USLCAP "
    "daily returns give the within-month path. No annual anchor. Model-derived."
)
FF_DEVELOPED_NOTES = (
    "Daily developed-market total return from Fama/French Developed 3 Factors: Mkt-RF + RF. "
    "Developed markets only; excludes emerging markets and is not an investable ETF."
)
VT_NOTES = (
    "Observed Vanguard Total World Stock ETF adjusted-close total return via Yahoo. "
    "Includes developed and emerging markets, net of ETF expenses."
)

# Public annual MSCI World gross total returns used only to anchor the 1970-1989 model segment.
# Source notes are recorded in methodology/source files. Values are decimal returns.
MSCI_WORLD_GROSS_ANNUAL_RETURNS = {
    1970: Decimal("-0.0198"),
    1971: Decimal("0.1956"),
    1972: Decimal("0.2355"),
    1973: Decimal("-0.1451"),
    1974: Decimal("-0.2448"),
    1975: Decimal("0.3450"),
    1976: Decimal("0.1471"),
    1977: Decimal("0.0500"),
    1978: Decimal("0.1822"),
    1979: Decimal("0.1267"),
    1980: Decimal("0.2772"),
    1981: Decimal("-0.0330"),
    1982: Decimal("0.1127"),
    1983: Decimal("0.2328"),
    1984: Decimal("0.0577"),
    1985: Decimal("0.4177"),
    1986: Decimal("0.4280"),
    1987: Decimal("0.1676"),
    1988: Decimal("0.2395"),
    1989: Decimal("0.1719"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end-date", default=date.today().isoformat(), help="Inclusive end date, YYYY-MM-DD.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--refresh-historical-sources", action="store_true", help="Refetch the fixed Fama/French pre-VT history; retain a valid cache if unavailable.")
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


def _exchange_tz(meta: dict):
    timezone_name = meta.get("exchangeTimezoneName", "America/New_York")
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(seconds=int(meta.get("gmtoffset", 0))))


def close_series(payload: dict, field: str = "adjclose") -> dict[str, float]:
    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp") or []
    quote = result["indicators"]["quote"][0]
    adjclose = result.get("indicators", {}).get("adjclose", [{}])[0].get("adjclose", [])
    exchange_tz = _exchange_tz(result.get("meta", {}))

    values: dict[str, float] = {}
    for index, timestamp in enumerate(timestamps):
        if field == "adjclose":
            value = adjclose[index] if index < len(adjclose) else None
        else:
            value = quote.get(field, [None])[index]
        if value is None:
            continue
        day = (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=timestamp)).astimezone(exchange_tz).date().isoformat()
        values[day] = float(value)
    return values


def fetch_ken_french_zip(raw_dir: Path, refresh: bool = False) -> tuple[Path, str]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / KEN_FRENCH_ZIP_NAME

    def validate(content: bytes) -> None:
        returns = load_ff_developed_returns(io.BytesIO(content))
        validate_dated_rows(
            [{"Date": day} for day in sorted(returns)],
            "1990-07-02", "2008-06-26", 4500, value_columns=(),
        )

    def fetch() -> bytes:
        response = requests.get(KEN_FRENCH_DEVELOPED_DAILY_URL, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        return response.content

    _, mode = load_historical_source(
        path, lambda source: source.read_bytes(), lambda target, value: target.write_bytes(value),
        validate, fetch, refresh=refresh,
    )
    return path, mode


def load_ff_developed_returns(zip_path: Path | io.BytesIO) -> dict[str, Decimal]:
    with zipfile.ZipFile(zip_path) as archive:
        text = archive.read(KEN_FRENCH_CSV_NAME).decode("utf-8", errors="replace")

    returns: dict[str, Decimal] = {}
    reader = csv.reader(text.splitlines())
    header_seen = False
    for raw_row in reader:
        if not raw_row:
            continue
        first = raw_row[0].strip()
        if first == "":
            header_seen = True
            continue
        if not header_seen or not first.isdigit() or len(first) != 8:
            continue
        mkt_rf = Decimal(raw_row[1].strip())
        rf = Decimal(raw_row[4].strip())
        if mkt_rf == Decimal("-99.99") or rf == Decimal("-99.99"):
            continue
        parsed = date(int(first[:4]), int(first[4:6]), int(first[6:8])).isoformat()
        returns[parsed] = (mkt_rf + rf) / Decimal("100")
    if not returns:
        raise RuntimeError("No Fama/French developed-market daily returns parsed")
    return returns


def load_uslcap_returns(path: Path) -> list[tuple[str, Decimal | None]]:
    if not path.exists():
        raise RuntimeError(f"USLCAP base dataset not found: {path}")
    rows: list[tuple[str, Decimal | None]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            tr = row["Total Return"].strip()
            rows.append((row["Date"], Decimal(tr) if tr else None))
    rows.sort(key=lambda item: item[0])
    return rows


EXUS_COUNTRIES = ("DEU", "JPN", "GBR", "CAN", "FRA", "AUS", "ITA", "NLD", "CHE", "SWE", "ESP", "DNK", "NOR", "FIN", "BEL")
OECD_SHARE_PRICES_URL = (
    "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/"
    ".M.SHARE......?startPeriod=1969-01&endPeriod=1990-12&format=csvfilewithlabels"
)
OECD_SHARE_PRICES_CACHE = f"{ASSET_ID}_oecd_share_prices_1969_1990.csv"
JST_CACHE = f"{ASSET_ID}_jst_macrohistory_r6.xlsx"


def parse_oecd_share_prices(text: str) -> dict[str, dict[str, float]]:
    """Monthly OECD share price index levels by ISO-3 country and YYYY-MM."""
    prices: dict[str, dict[str, float]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("MEASURE") != "SHARE" or row.get("FREQ") != "M" or not row.get("OBS_VALUE"):
            continue
        value = float(row["OBS_VALUE"])
        if math.isfinite(value) and value > 0:
            prices.setdefault(row["REF_AREA"], {})[row["TIME_PERIOD"]] = value
    return prices


def fetch_oecd_share_prices(raw_dir: Path, refresh: bool = False) -> tuple[dict[str, dict[str, float]], str, Path]:
    path = raw_dir / OECD_SHARE_PRICES_CACHE

    def validate(text: str) -> None:
        prices = parse_oecd_share_prices(text)
        for iso in ("USA", "JPN", "GBR", "DEU", "FRA", "CAN"):
            series = prices.get(iso, {})
            if "1969-12" not in series or "1990-06" not in series:
                raise ValueError(f"OECD share prices lack {iso} 1969-12 through 1990-06")

    def fetch() -> str:
        response = requests.get(OECD_SHARE_PRICES_URL, timeout=300, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        return response.text

    text, mode = load_historical_source(
        path, lambda source: source.read_text(encoding="utf-8"),
        lambda target, value: target.write_text(value, encoding="utf-8"), validate, fetch, refresh=refresh,
    )
    return parse_oecd_share_prices(text), mode, path


def _previous_month(month: str) -> str:
    year, number = int(month[:4]), int(month[5:7])
    return f"{year - 1}-12" if number == 1 else f"{year}-{number - 1:02d}"


def exus_monthly_returns(
    months: list[str],
    share_prices: dict[str, dict[str, float]],
    fx_levels: dict[str, dict[str, float]],
    jst_records: list[dict[str, str]],
) -> dict[str, tuple[Decimal, Decimal]]:
    """Ex-U.S. USD equity return and U.S. GDP weight for each month.

    Each country's USD return is its OECD share-price change converted at month-end BIS
    exchange rates (local currency per USD) plus one twelfth of its JST dividend-price ratio
    for the year (the ex-U.S. mean when JST has none). Countries are weighted by prior-year
    JST real GDP (`rgdpmad` x `pop`) among those with prices and FX for both month ends; the
    U.S. weight is its real-GDP share of the same set plus the U.S.
    """
    real_gdp: dict[tuple[str, int], Decimal] = {}
    dividend_yield: dict[tuple[str, int], Decimal] = {}
    for row in jst_records:
        if not row.get("year") or not row.get("iso"):
            continue
        key = (row["iso"], int(float(row["year"])))
        if row.get("rgdpmad") and row.get("pop"):
            real_gdp[key] = Decimal(row["rgdpmad"]) * Decimal(row["pop"])
        if row.get("eq_dp"):
            dividend_yield[key] = Decimal(row["eq_dp"])
    month_end_fx = {
        iso: {day[:7]: level for day, level in sorted(series.items())} for iso, series in fx_levels.items()
    }
    result: dict[str, tuple[Decimal, Decimal]] = {}
    for month in months:
        previous = _previous_month(month)
        year = int(month[:4])
        available_yields = [dividend_yield[(iso, year)] for iso in EXUS_COUNTRIES if (iso, year) in dividend_yield]
        mean_yield = sum(available_yields) / len(available_yields) if available_yields else Decimal("0")
        weighted = Decimal("0")
        exus_gdp = Decimal("0")
        for iso in EXUS_COUNTRIES:
            prices, rates = share_prices.get(iso, {}), month_end_fx.get(iso, {})
            gdp = real_gdp.get((iso, year - 1))
            if gdp is None or month not in prices or previous not in prices or month not in rates or previous not in rates:
                continue
            price_return = Decimal(str(prices[month])) / Decimal(str(prices[previous]))
            currency = Decimal(str(rates[previous])) / Decimal(str(rates[month]))
            income = dividend_yield.get((iso, year), mean_yield) / Decimal("12")
            weighted += gdp * (price_return * currency - Decimal("1") + income)
            exus_gdp += gdp
        us_gdp = real_gdp.get(("USA", year - 1))
        if exus_gdp <= 0 or us_gdp is None:
            raise RuntimeError(f"No ex-U.S. equity return or U.S. GDP for {month}")
        result[month] = (weighted / exus_gdp, us_gdp / (us_gdp + exus_gdp))
    return result


def global_path_returns(
    uslcap: list[tuple[str, Decimal | None]],
    end_before: str,
    exus: dict[str, tuple[Decimal, Decimal]],
) -> dict[str, tuple[Decimal, str]]:
    """Daily early-segment returns and flags before the Fama/French developed daily series.

    Month m compounds to W_m = w_US * (U_m - 1) + (1 - w_US) * X_m, where U_m compounds the
    USLCAP daily returns of the month and X_m is the ex-U.S. USD return. A constant log
    overlay within the month keeps USLCAP's daily shape. In 1970-1989 a further constant
    daily log overlay per calendar year makes the year compound exactly to MSCI World
    gross; 1990 has no annual anchor.
    """
    by_month: dict[str, list[tuple[str, Decimal]]] = {}
    for day, ret in uslcap:
        if START_DATE.isoformat() <= day < end_before and ret is not None:
            by_month.setdefault(day[:7], []).append((day, ret))
    month_overlay: dict[str, Decimal] = {}
    month_log_target: dict[str, Decimal] = {}
    for month, items in by_month.items():
        us_growth = Decimal("1")
        for _, ret in items:
            us_growth *= Decimal("1") + ret
        if month not in exus:
            raise RuntimeError(f"No ex-U.S. path for {month}")
        exus_return, us_weight = exus[month]
        target = us_weight * (us_growth - Decimal("1")) + (Decimal("1") - us_weight) * exus_return
        month_log_target[month] = (Decimal("1") + target).ln()
        month_overlay[month] = (month_log_target[month] - us_growth.ln()) / Decimal(len(items))
    annual_overlay: dict[int, Decimal] = {}
    for year, anchor in MSCI_WORLD_GROSS_ANNUAL_RETURNS.items():
        months = [month for month in by_month if int(month[:4]) == year]
        days = sum(len(by_month[month]) for month in months)
        if days:
            path = sum(month_log_target[month] for month in months)
            annual_overlay[year] = ((Decimal("1") + anchor).ln() - path) / Decimal(days)
    returns: dict[str, tuple[Decimal, str]] = {}
    for month, items in by_month.items():
        year = int(month[:4])
        flag = MSCI_ANNUAL_SCALED_FLAG if year in annual_overlay else GLOBAL_PATH_GAP_FLAG
        overlay = month_overlay[month] + annual_overlay.get(year, Decimal("0"))
        multiplier = overlay.exp()
        for day, ret in items:
            returns[day] = ((Decimal("1") + ret) * multiplier - Decimal("1"), flag)
    return returns


def round_decimal(value: Decimal) -> str:
    return f"{value:.10f}".rstrip("0").rstrip(".")


def build_rows(
    uslcap_returns: list[tuple[str, Decimal | None]],
    ff_returns: dict[str, Decimal],
    vt_adj: dict[str, float],
    end_date: date,
    exus: dict[str, tuple[Decimal, Decimal]],
) -> tuple[list[dict[str, str]], dict]:
    ff_start = min(ff_returns)
    vt_dates = sorted(vt_adj)
    if not vt_dates:
        raise RuntimeError("No VT adjusted-close data fetched")
    vt_inception = vt_dates[0]
    early = global_path_returns(uslcap_returns, ff_start, exus)

    all_dates = sorted({
        day for day, _ in uslcap_returns if START_DATE.isoformat() <= day <= end_date.isoformat()
    } | {day for day in ff_returns if day <= end_date.isoformat()} | {day for day in vt_adj if day <= end_date.isoformat()})

    rows: list[dict[str, str]] = []
    level = Decimal("100")
    previous_vt_adj: float | None = None
    segment_counts: dict[str, int] = {}

    for current in all_dates:
        if current < START_DATE.isoformat() or current > end_date.isoformat():
            continue

        if not rows:
            rows.append(_row(current, level, "", MSCI_ANNUAL_SCALED_FLAG, MSCI_ANNUAL_SOURCE, MSCI_ANNUAL_NOTES))
            if current in vt_adj:
                previous_vt_adj = vt_adj[current]
            segment_counts[MSCI_ANNUAL_SCALED_FLAG] = segment_counts.get(MSCI_ANNUAL_SCALED_FLAG, 0) + 1
            continue

        if current > vt_inception and current in vt_adj and previous_vt_adj is not None:
            daily_return = Decimal(str(vt_adj[current])) / Decimal(str(previous_vt_adj)) - Decimal("1")
            flag, source, notes = VT_FLAG, VT_SOURCE, VT_NOTES
        elif current in ff_returns and current <= vt_inception:
            daily_return = ff_returns[current]
            flag, source, notes = FF_DEVELOPED_FLAG, FF_DEVELOPED_SOURCE, FF_DEVELOPED_NOTES
        elif current in early:
            daily_return, flag = early[current]
            if flag == MSCI_ANNUAL_SCALED_FLAG:
                source, notes = MSCI_ANNUAL_SOURCE, MSCI_ANNUAL_NOTES
            else:
                source, notes = GLOBAL_PATH_GAP_SOURCE, GLOBAL_PATH_GAP_NOTES
        else:
            continue

        level *= Decimal("1") + daily_return
        rows.append(_row(current, level, daily_return, flag, source, notes))
        segment_counts[flag] = segment_counts.get(flag, 0) + 1
        if current in vt_adj:
            previous_vt_adj = vt_adj[current]

    metadata = {
        "ff_developed_start": ff_start,
        "vt_inception": vt_inception,
        "segment_counts": segment_counts,
    }
    return rows, metadata


def _row(day: str, level: Decimal, daily_return: Decimal | str, flag: str, source: str, notes: str) -> dict[str, str]:
    ret = "" if daily_return == "" else round_decimal(daily_return)  # type: ignore[arg-type]
    return {
        "Date": day,
        "Open": "",
        "High": "",
        "Low": "",
        "Close": round_decimal(level),
        "Adj Close": round_decimal(level),
        "Volume": "",
        "Price Return": ret,
        "Total Return": ret,
        "Source": source,
        "Quality Flag": flag,
        "Source Notes": notes,
    }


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


def write_build_metadata(
    path: Path,
    rows: list[dict[str, str]],
    csv_path: Path,
    parquet_written: bool,
    extra: dict,
) -> None:
    metadata = {
        "asset_id": ASSET_ID,
        "asset_name": ASSET_NAME,
        "alias": ALIAS,
        "build_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "row_count": len(rows),
        "first_date": rows[0]["Date"] if rows else None,
        "last_date": rows[-1]["Date"] if rows else None,
        "csv_path": csv_path.relative_to(path.parent.parent.parent).as_posix(),
        "csv_sha256": checksum(csv_path),
        "parquet_written": parquet_written,
        "quality_flags": sorted({row["Quality Flag"] for row in rows}),
        **extra,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def load_exus_path(
    raw_dir: Path, uslcap_returns: list[tuple[str, Decimal | None]], end_before: str, refresh: bool = False,
) -> tuple[dict[str, tuple[Decimal, Decimal]], dict]:
    """Ex-U.S. monthly returns and U.S. weights for every month of the early segment."""
    share_prices, share_mode, share_path = fetch_oecd_share_prices(raw_dir, refresh)
    jst_bytes = cached_binary(raw_dir, JST_CACHE, JST_URL, refresh, "JST Macrohistory workbook")
    fx_levels = fetch_bis_fx(raw_dir, refresh)
    months = sorted({day[:7] for day, ret in uslcap_returns if START_DATE.isoformat() <= day < end_before and ret is not None})
    exus = exus_monthly_returns(months, share_prices, fx_levels, parse_jst_rows(jst_bytes))
    sources = {
        "oecd_share_prices": source_record(share_path, share_mode),
        "jst_macrohistory": source_record(raw_dir / JST_CACHE, "fetched" if refresh else "cached"),
        "bis_daily_fx": source_record(raw_dir / "global_bonds_bis_fx.json", "fetched" if refresh else "cached"),
    }
    return exus, sources


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    end_date = date.fromisoformat(args.end_date)

    raw_dir = root / "sources" / "raw"
    ff_zip, ff_mode = fetch_ken_french_zip(raw_dir, refresh=args.refresh_historical_sources)
    vt_payload = fetch_chart(VT_SYMBOL, end_date, VT_FETCH_START)
    vt_raw = raw_dir / f"{ASSET_ID}_yahoo_vt_chart.json"
    vt_raw.write_text(json.dumps(vt_payload), encoding="utf-8")

    uslcap_returns = load_uslcap_returns(root / "data" / "processed" / "us_large_cap_sp500.csv")
    ff_returns = load_ff_developed_returns(ff_zip)
    vt_adj = close_series(vt_payload, "adjclose")
    exus, exus_sources = load_exus_path(raw_dir, uslcap_returns, min(ff_returns), args.refresh_historical_sources)
    rows, extra = build_rows(uslcap_returns, ff_returns, vt_adj, end_date, exus)
    extra["historical_sources"] = {"fama_french_developed_daily": source_record(ff_zip, ff_mode), **exus_sources}
    if not rows:
        raise RuntimeError("No global stock rows were built")

    interim_csv = root / "data" / "interim" / f"{ASSET_ID}.csv"
    processed_csv = root / "data" / "processed" / f"{ASSET_ID}.csv"
    processed_parquet = root / "data" / "processed" / f"{ASSET_ID}.parquet"
    write_csv(interim_csv, rows)
    write_csv(processed_csv, rows)
    parquet_written = write_parquet_if_available(processed_csv, processed_parquet)
    write_build_metadata(root / "sources" / "manifests" / f"{ASSET_ID}_build.json", rows, processed_csv, parquet_written, extra)

    print(f"Wrote {len(rows)} rows to {processed_csv}")
    print(f"Date range: {rows[0]['Date']} to {rows[-1]['Date']}")
    print(f"Segments: {extra['segment_counts']}")
    if parquet_written:
        print(f"Wrote Parquet to {processed_parquet}")
    else:
        print("Parquet not written because pandas/pyarrow is unavailable")


if __name__ == "__main__":
    main()

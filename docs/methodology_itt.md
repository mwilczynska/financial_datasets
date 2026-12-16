# ITT — Intermediate-Term U.S. Treasury (IEF-like, 7-10 Year)

Dataset identifier: `intermediate_term_us_treasury`

Backtest alias: `ITT`

Status: complete model-derived public-source dataset; CRSP/WRDS constituent-level build is the preferred future upgrade

## Asset Definition

`ITT` approximates IEF-like intermediate-duration nominal U.S. Treasury exposure: bonds with roughly 7-10 years remaining maturity, with coupon/distribution reinvestment reflected in `Adj Close` and `Total Return`.

- `Close`: normalized price-return index (no OHLCV; source data is fund/model-level, not tick-level).
- `Adj Close`: normalized total-return index including coupon carry.
- `Price Return` and `Total Return` differ because coupons are included in `Adj Close` but not in `Close`.

## Output Files

| File | Path |
|---|---|
| CSV | `data/processed/intermediate_term_us_treasury.csv` |
| Parquet | `data/processed/intermediate_term_us_treasury.parquet` |
| Manifest | `sources/manifests/intermediate_term_us_treasury.yml` |
| Citation notes | `sources/citations/intermediate_term_us_treasury.md` |
| Build script | `src/build_intermediate_term_us_treasury.py` |
| Update script | `src/update_intermediate_term_us_treasury.py` |
| Test file | `tests/validation/test_intermediate_term_us_treasury_contract.py` |

Coverage starts on `1969-12-31`, a base observation; the first return is 1970-01-02. The pre-VFITX segment is model-derived, not observed fund or index history.

## Source Chain

| Segment | Dates | Source | Quality flag |
|---|---|---|---|
| Fed model, month-ends anchored to McCulloch–Kwon | 1969-12-31 – 1971-07-30 | Fed curve daily path; each month compounds to an 8.5-year par bond on McCulloch–Kwon month-end zero curves | `model_fed_yield_curve_8pt5y_par_month_end_anchored_to_mcculloch_kwon` |
| Fed model, extrapolated | 1971-08-02 – 1971-08-13 | Fed curve extrapolated beyond its longest published maturity (7 years) | `model_fed_yield_curve_8pt5y_par_extrapolated_beyond_published_maturities` |
| Fed model | 1971-08-16 – 1991-10-28 | Federal Reserve nominal yield curve, 8.5-year synthetic par Treasury | `model_fed_yield_curve_8pt5y_par_treasury_total_return` |
| VFITX proxy | 1991-10-29 – 2002-07-30 | Yahoo Finance chart API, VFITX adjusted close | `observed_yahoo_vfitx_intermediate_treasury_total_return_proxy` |
| IEF observed | 2002-07-31 – present | Yahoo Finance chart API, IEF adjusted close | `observed_yahoo_ief_7_10_treasury_total_return` |

The 8.5-year synthetic maturity approximates the midpoint of the IEF 7-10 year target maturity band.

## Production Sources

- **Federal Reserve Nominal Yield Curve CSV** (`https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv`): daily fitted nominal zero-curve parameters from 1961 to present; used to price a synthetic 8.5-year constant-maturity par Treasury.
- **McCulloch–Kwon month-end zero curves** (`https://www.asc.ohio-state.edu/mcculloch.2/ts/mcckwon/zeroyld1`, 1946-12 to 1985-08, continuously compounded, fitted on actual Treasury bonds including long maturities): month-end anchor for 1970-01 to 1971-07, when the Fed curve publishes nothing beyond 7 years. Reproduction is permitted with a citation of McCulloch and Kwon (1993), Ohio State University working paper 93-6.
- **Yahoo Finance chart API VFITX**: Vanguard Intermediate-Term Treasury Fund Investor Shares adjusted-close returns from approximately 1991-10-29 until IEF history is available.
- **Yahoo Finance chart API IEF**: iShares 7-10 Year Treasury Bond ETF adjusted-close returns from approximately 2002-07-31 onward.

## Validation Sources

- **Raw VFITX Yahoo chart payload**: exact daily return match against the processed VFITX segment.
- **Raw IEF Yahoo chart payload**: exact daily return match against the processed IEF segment.
- **Federal Reserve yield curve raw CSV**: rebuilds the model-derived pre-VFITX `Adj Close`, which compounds from 100 to about 687 by 1991-10-28 (9.2% a year; 0.16 points a year below the version published before December 2026, see the [2026-12-16 correction](operations/2026-12-16-treasury-model-correction.md)).

## Rejected or Limited Sources

- **CRSP/WRDS constituent-level data**: preferred future upgrade; requires a licensed subscription.

## Build Method

1. Download the Federal Reserve nominal yield curve CSV; store under `sources/raw/`.
2. For each step between consecutive Fed curve dates from `1969-12-31` until VFITX adjusted fund returns begin:
   a. On the earlier date, issue a 8.5-year semi-annual Treasury whose coupon prices it at par on that day's fitted zero curve (zero rates interpolated between the published `SVENY` maturities, Svensson parameters where a maturity is not published).
   b. Roll every cash flow forward by the calendar days to the next curve date and reprice it on that curve (`src/treasury_model.py`); a weekend or holiday accrues its full calendar time.
   c. `Total Return` = change in dirty price, so coupon income is counted once; `Price Return` = change in clean price (dirty price less the coupon accrued over the elapsed days).
   d. Compound cumulative `Close` and `Adj Close` levels starting at 100.
   e. Before 1971-08-16 the Fed curve publishes no 8–10-year yields, so the 8.5-year cash flows are priced on the Svensson curve extrapolated beyond 7 years. For each month from 1970-01 to 1971-07, price the same par-bond step on McCulloch–Kwon month-end zero curves (linear in maturity) and apply constant log overlays (price and total return separately) so the month's Fed-curve daily returns compound to it; the 1969-12-31 base row makes January 1970 a full month. The ten rows from 1971-08-02 to 1971-08-13 stay extrapolated and are flagged.
3. Splice VFITX adjusted-close returns from the first available VFITX return date through the day before IEF daily returns are usable.
4. Splice IEF adjusted-close returns from the first available IEF return date onward.
5. Normalize the full series: `Close` starts at 100 and compounds source price returns; `Adj Close` starts at 100 and compounds source total returns.
6. Mark each row with a source-specific quality flag.

The Fed model segment produces cumulative levels, not one-day relative values, before splicing.

## Update Method

The ordinary update starts from the committed processed CSV, fetches a 14-calendar-day Yahoo overlap, preserves unchanged historical rows, and compounds only revised or new observations. It rewrites CSV, Parquet, interim CSV, and build metadata together. A full historical reconstruction remains available with `--full-rebuild`; it requires the documented historical sources. The live input is Yahoo IEF, with `Close` from price returns and `Adj Close` from adjusted-close returns. Fed/VFITX history is preserved from the committed baseline.

## Tests

`tests/validation/test_intermediate_term_us_treasury_contract.py` covers:

- Yahoo-compatible schema and required column order.
- First observation date of `1969-12-31`.
- Unique sorted dates.
- Positive `Close` and `Adj Close` levels throughout.
- `Price Return` arithmetic from `Close`.
- `Total Return` arithmetic from `Adj Close`.
- Fed model segment is present, starts on `1969-12-31`, ends before `1991-11-01`, and has cumulative `Adj Close` growth above 150.
- `tests/automation/test_treasury_model.py` checks the shared par-bond model on unchanged curves.
- Exact daily `Total Return` match against raw Yahoo VFITX adjusted-close returns for the VFITX segment (>2,000 rows checked).
- Exact daily `Total Return` match against raw Yahoo IEF adjusted-close returns for the IEF segment (>5,000 rows checked).

## Caveats

- The pre-1991 segment is model-derived from Federal Reserve yield curve parameters at a synthetic 8.5-year maturity. It must not be described as observed fund or constituent-level index history.
- Before 1971-08-16 the 8.5-year Fed yield is an extrapolation. At 123 month-ends in 1961-1971 it differs from McCulloch–Kwon's 8-year zero yield by +7.8 bp on average (standard deviation 9.8 bp; flat or linear extrapolation does no better), so the level is sound but month-to-month moves are noisy; the McCulloch–Kwon anchor (December 2026) raised 1970 from 16.40% to 17.15% and 1971 from 9.07% to 9.25%. The daily shape inside those months, and the ten August 1971 rows, remain extrapolated.
- VFITX is only a proxy for IEF-like intermediate Treasury exposure. Its maturity/duration profile and expense ratio differ from IEF's at any given date.
- IEF includes ETF expense, tracking, premium/discount, and trading effects.
- A true 1970+ constituent-level dataset requires CRSP/WRDS daily Treasury issue-level data, selecting nominal bonds with 7-10 years remaining maturity and computing coupon-aware daily holding-period returns.
